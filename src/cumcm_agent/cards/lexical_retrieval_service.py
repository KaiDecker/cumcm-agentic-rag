"""Deterministic BM25-style retrieval over published PaperCards."""

from __future__ import annotations

import hashlib
import json
import math
import re
import unicodedata
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path

from cumcm_agent.cards.enums import ReviewStatus
from cumcm_agent.cards.filters import CardQuery
from cumcm_agent.cards.lexical_retrieval_exceptions import (
    PaperCardLexicalIndexError,
    PaperCardLexicalIndexStaleError,
)
from cumcm_agent.cards.lexical_retrieval_schemas import (
    LEXICAL_INDEX_SCHEMA_VERSION,
    LEXICAL_TOKENIZER_VERSION,
    IndexedPaperCard,
    LexicalFieldContribution,
    LexicalIndexState,
    LexicalIndexWriteAction,
    MethodEvidenceBacklink,
    PaperCardLexicalBuildResult,
    PaperCardLexicalIndex,
    PaperCardLexicalIndexStatus,
    PaperCardLexicalSearchHit,
    PaperCardLexicalSearchRequest,
    PaperCardLexicalSearchResult,
)
from cumcm_agent.cards.lexical_retrieval_store import JsonPaperCardLexicalIndexStore
from cumcm_agent.cards.repository import JsonPaperCardRepository
from cumcm_agent.cards.schemas import PaperCard, utc_now

_ELIGIBLE_REVIEW_STATUSES = frozenset({ReviewStatus.PUBLISHED, ReviewStatus.TRUSTED})
_SEGMENT_PATTERN = re.compile(r"[a-z0-9]+(?:[._+-][a-z0-9]+)*|[\u3400-\u4dbf\u4e00-\u9fff]+")

FIELD_WEIGHTS: Mapping[str, float] = {
    "title": 4.0,
    "keywords": 3.5,
    "methods": 3.5,
    "problem_types": 2.8,
    "task_types": 2.8,
    "competition": 2.2,
    "model_chain": 2.0,
    "problem_context": 1.5,
    "research_objective": 1.5,
    "authors": 1.3,
    "summary": 1.2,
    "reusable_parts": 1.2,
    "actual_validation": 1.0,
}
BM25_K1 = 1.2
BM25_B = 0.75


def normalize_lexical_text(value: str) -> str:
    """Normalize Unicode width, case, and whitespace for lexical comparison."""

    normalized = unicodedata.normalize("NFKC", value).casefold()
    return " ".join(normalized.split())


def tokenize_lexical_text(value: str) -> tuple[str, ...]:
    """Tokenize English/numeric runs and Chinese runs with deterministic bigrams."""

    normalized = normalize_lexical_text(value)
    tokens: list[str] = []
    for segment in _SEGMENT_PATTERN.findall(normalized):
        if _contains_cjk(segment):
            tokens.append(segment)
            if len(segment) > 1:
                tokens.extend(segment[index : index + 2] for index in range(len(segment) - 1))
        else:
            tokens.append(segment)
    return tuple(tokens)


def sha256_card_payload(card: PaperCard) -> str:
    """Return a stable hash of one validated PaperCard payload."""

    return _sha256_json(card.model_dump(mode="json"))


class PaperCardLexicalRetrievalService:
    """Build and query a private lexical index over formal PaperCards only."""

    def __init__(
        self,
        private_root: str | Path,
        *,
        card_root: str | Path = "data/cards",
    ) -> None:
        self.card_repository = JsonPaperCardRepository(card_root)
        self.index_store = JsonPaperCardLexicalIndexStore(private_root)

    def build(self) -> PaperCardLexicalBuildResult:
        """Create, update, or idempotently reuse the current lexical index."""

        cards = self._eligible_cards()
        candidate = self._build_index(cards)
        if self.index_store.exists():
            current = self.index_store.load()
            if _same_index_content(current, candidate):
                return PaperCardLexicalBuildResult(
                    action=LexicalIndexWriteAction.REUSED,
                    index_path=str(self.index_store.index_path),
                    index=current,
                )
            action = LexicalIndexWriteAction.UPDATED
        else:
            action = LexicalIndexWriteAction.CREATED

        path = self.index_store.save(candidate)
        return PaperCardLexicalBuildResult(
            action=action,
            index_path=str(path),
            index=candidate,
        )

    def status(self) -> PaperCardLexicalIndexStatus:
        """Compare the persisted index with the current eligible card corpus."""

        cards = self._eligible_cards()
        current_corpus_sha256 = _corpus_sha256(cards)
        current_count = len(cards)
        if not self.index_store.exists():
            return PaperCardLexicalIndexStatus(
                state=LexicalIndexState.MISSING,
                index_path=str(self.index_store.index_path),
                current_corpus_sha256=current_corpus_sha256,
                current_document_count=current_count,
            )

        index = self.index_store.load()
        is_current = _index_matches_current_corpus(index, cards)
        return PaperCardLexicalIndexStatus(
            state=LexicalIndexState.CURRENT if is_current else LexicalIndexState.STALE,
            index_path=str(self.index_store.index_path),
            stored_index_id=index.index_id,
            stored_corpus_sha256=index.corpus_sha256,
            current_corpus_sha256=current_corpus_sha256,
            stored_document_count=index.document_count,
            current_document_count=current_count,
        )

    def search(self, request: PaperCardLexicalSearchRequest) -> PaperCardLexicalSearchResult:
        """Search one current index and return deterministic score explanations."""

        if not self.index_store.exists():
            raise PaperCardLexicalIndexError("build the PaperCard lexical index before searching")

        cards = self._eligible_cards()
        index = self.index_store.load()
        if not _index_matches_current_corpus(index, cards):
            raise PaperCardLexicalIndexStaleError(
                "PaperCard lexical index is stale; rebuild it before searching"
            )

        query_tokens = tokenize_lexical_text(request.query)
        if not query_tokens:
            raise PaperCardLexicalIndexError("query produced no searchable lexical tokens")

        candidates = tuple(
            document for document in index.documents if _matches_filters(document, request)
        )
        card_map = {card.card_id: card for card in cards}
        scored = self._score_documents(candidates, query_tokens)
        hits: list[PaperCardLexicalSearchHit] = []
        for rank, (document, score, contributions) in enumerate(scored[: request.limit], start=1):
            card = card_map[document.card_id]
            hits.append(
                PaperCardLexicalSearchHit(
                    rank=rank,
                    card_id=document.card_id,
                    title=document.title,
                    score=score,
                    publication_year=document.publication_year,
                    paper_kind=document.paper_kind,
                    review_status=document.review_status,
                    contest_name=document.contest_name,
                    problem_code=document.problem_code,
                    field_contributions=contributions,
                    evidence_backlinks=_method_evidence_backlinks(
                        card,
                        query_tokens=query_tokens,
                        requested_methods=request.methods,
                    ),
                )
            )

        return PaperCardLexicalSearchResult(
            index_id=index.index_id,
            corpus_sha256=index.corpus_sha256,
            query=request.query,
            query_tokens=query_tokens,
            total_candidates=len(candidates),
            hits=tuple(hits),
        )

    def _eligible_cards(self) -> list[PaperCard]:
        query = CardQuery(
            review_statuses=_ELIGIBLE_REVIEW_STATUSES,
            include_archived=False,
        )
        cards = self.card_repository.list_cards(query)
        return sorted(cards, key=lambda card: card.card_id)

    def _build_index(self, cards: Sequence[PaperCard]) -> PaperCardLexicalIndex:
        corpus_sha256 = _corpus_sha256(cards)
        configuration_sha256 = _configuration_sha256()
        index_id = _expected_index_id(
            corpus_sha256=corpus_sha256,
            configuration_sha256=configuration_sha256,
        )
        documents = tuple(_index_card(card) for card in cards)
        return PaperCardLexicalIndex(
            index_id=index_id,
            corpus_sha256=corpus_sha256,
            configuration_sha256=configuration_sha256,
            document_count=len(documents),
            documents=documents,
            generated_at=utc_now(),
        )

    def _score_documents(
        self,
        documents: Sequence[IndexedPaperCard],
        query_tokens: Sequence[str],
    ) -> list[tuple[IndexedPaperCard, float, tuple[LexicalFieldContribution, ...]]]:
        if not documents:
            return []

        query_counts = Counter(query_tokens)
        document_frequency = {
            token: sum(
                1
                for document in documents
                if any(token in field_tokens for field_tokens in document.fields.values())
            )
            for token in query_counts
        }
        average_lengths = {
            field: sum(len(document.fields.get(field, ())) for document in documents)
            / len(documents)
            for field in FIELD_WEIGHTS
        }

        scored: list[tuple[IndexedPaperCard, float, tuple[LexicalFieldContribution, ...]]] = []
        for document in documents:
            field_contributions: list[LexicalFieldContribution] = []
            total_score = 0.0
            for field, weight in FIELD_WEIGHTS.items():
                field_tokens = document.fields.get(field, ())
                if not field_tokens:
                    continue
                term_counts = Counter(field_tokens)
                field_score = 0.0
                matched_tokens: list[str] = []
                average_length = average_lengths[field] or 1.0
                length = len(field_tokens)
                for token, query_frequency in query_counts.items():
                    term_frequency = term_counts[token]
                    if term_frequency == 0:
                        continue
                    matched_tokens.append(token)
                    frequency = document_frequency[token]
                    inverse_document_frequency = math.log(
                        1.0 + (len(documents) - frequency + 0.5) / (frequency + 0.5)
                    )
                    denominator = term_frequency + BM25_K1 * (
                        1.0 - BM25_B + BM25_B * length / average_length
                    )
                    field_score += (
                        query_frequency
                        * weight
                        * inverse_document_frequency
                        * (term_frequency * (BM25_K1 + 1.0) / denominator)
                    )
                if field_score > 0.0:
                    rounded = round(field_score, 8)
                    if rounded <= 0.0:
                        continue
                    total_score += rounded
                    field_contributions.append(
                        LexicalFieldContribution(
                            field=field,
                            score=rounded,
                            matched_tokens=tuple(sorted(set(matched_tokens))),
                        )
                    )
            if total_score <= 0.0:
                continue
            field_contributions.sort(key=lambda item: (-item.score, item.field))
            scored.append(
                (
                    document,
                    round(total_score, 8),
                    tuple(field_contributions),
                )
            )

        scored.sort(
            key=lambda item: (
                -item[1],
                -item[0].publication_year,
                item[0].card_id,
            )
        )
        return scored


def _index_card(card: PaperCard) -> IndexedPaperCard:
    competition_values: list[str] = []
    contest_name: str | None = None
    problem_code: str | None = None
    if card.competition is not None:
        contest_name = card.competition.contest_name
        problem_code = card.competition.problem_code
        competition_values.extend(
            value
            for value in (
                card.competition.contest_name,
                card.competition.problem_code,
                card.competition.paper_code,
                card.competition.award_level,
            )
            if value is not None
        )
        competition_values.extend(card.competition.subquestions)
    if card.academic is not None:
        competition_values.extend(value for value in (card.academic.venue,) if value is not None)
        competition_values.extend(card.academic.research_contributions)
        competition_values.extend(card.academic.baselines)
        competition_values.extend(card.academic.theoretical_support)

    method_values: list[str] = []
    method_names: list[str] = []
    for method in card.methods_used:
        method_names.extend(
            value for value in (method.name, method.normalized_name) if value is not None
        )
        method_values.extend(
            value
            for value in (
                method.name,
                method.normalized_name,
                method.role.value,
                method.used_for,
            )
            if value is not None
        )

    raw_fields: dict[str, Iterable[str]] = {
        "title": (card.title,),
        "authors": card.authors,
        "keywords": card.keywords,
        "problem_types": card.problem_types,
        "task_types": card.task_types,
        "problem_context": (card.problem_context,),
        "research_objective": (card.research_objective,),
        "model_chain": card.model_chain,
        "methods": method_values,
        "summary": (card.summary,),
        "actual_validation": card.actual_validation,
        "reusable_parts": card.reusable_parts,
        "competition": competition_values,
    }
    fields = {
        field: tuple(token for value in values if value for token in tokenize_lexical_text(value))
        for field, values in raw_fields.items()
    }
    evidence_levels = tuple(
        sorted({source.evidence_level for source in card.sources}, key=lambda item: item.value)
    )
    normalized_method_names = tuple(
        sorted({normalize_lexical_text(name) for name in method_names if name})
    )
    return IndexedPaperCard(
        card_id=card.card_id,
        card_sha256=sha256_card_payload(card),
        title=card.title,
        publication_year=card.publication_year,
        available_for_simulation_from=card.available_for_simulation_from,
        paper_kind=card.paper_kind,
        review_status=card.review_status,
        contest_name=contest_name,
        problem_code=problem_code,
        evidence_levels=evidence_levels,
        method_names=normalized_method_names,
        fields=fields,
    )


def _matches_filters(
    document: IndexedPaperCard,
    request: PaperCardLexicalSearchRequest,
) -> bool:
    if document.review_status not in _ELIGIBLE_REVIEW_STATUSES:
        return False
    if (
        request.publication_year_from is not None
        and document.publication_year < request.publication_year_from
    ):
        return False
    if (
        request.publication_year_to is not None
        and document.publication_year > request.publication_year_to
    ):
        return False
    if request.simulation_year is not None and (
        document.available_for_simulation_from is None
        or request.simulation_year < document.available_for_simulation_from
    ):
        return False
    if request.paper_kinds and document.paper_kind not in request.paper_kinds:
        return False
    if request.evidence_levels and not set(request.evidence_levels).intersection(
        document.evidence_levels
    ):
        return False
    if request.contest_name is not None and (
        document.contest_name is None
        or normalize_lexical_text(document.contest_name)
        != normalize_lexical_text(request.contest_name)
    ):
        return False
    if request.problem_code is not None and (
        document.problem_code is None
        or normalize_lexical_text(document.problem_code)
        != normalize_lexical_text(request.problem_code)
    ):
        return False
    return all(
        any(_method_name_matches(requested, candidate) for candidate in document.method_names)
        for requested in request.methods
    )


def _method_name_matches(requested: str, candidate: str) -> bool:
    requested_normalized = normalize_lexical_text(requested)
    candidate_normalized = normalize_lexical_text(candidate)
    return (
        requested_normalized == candidate_normalized
        or requested_normalized in candidate_normalized
        or candidate_normalized in requested_normalized
    )


def _method_evidence_backlinks(
    card: PaperCard,
    *,
    query_tokens: Sequence[str],
    requested_methods: Sequence[str],
) -> tuple[MethodEvidenceBacklink, ...]:
    query_token_set = set(query_tokens)
    backlinks: list[MethodEvidenceBacklink] = []
    seen: set[tuple[object, ...]] = set()
    for method in card.methods_used:
        method_tokens = set(
            tokenize_lexical_text(
                " ".join(
                    value
                    for value in (method.name, method.normalized_name, method.used_for)
                    if value is not None
                )
            )
        )
        requested_match = any(
            _method_name_matches(requested, method.name)
            or (
                method.normalized_name is not None
                and _method_name_matches(requested, method.normalized_name)
            )
            for requested in requested_methods
        )
        if not requested_match and not query_token_set.intersection(method_tokens):
            continue
        for location in method.evidence_locations:
            key = (
                method.name,
                method.used_for,
                location.source_id,
                location.page_start,
                location.page_end,
                location.section,
                location.source_anchor,
            )
            if key in seen:
                continue
            seen.add(key)
            backlinks.append(
                MethodEvidenceBacklink(
                    method_name=method.name,
                    used_for=method.used_for,
                    source_id=location.source_id,
                    page_start=location.page_start,
                    page_end=location.page_end,
                    section=location.section,
                    source_anchor=location.source_anchor,
                )
            )
    backlinks.sort(
        key=lambda item: (
            item.method_name,
            item.page_start or 0,
            item.page_end or 0,
            item.source_anchor or "",
        )
    )
    return tuple(backlinks)


def _corpus_sha256(cards: Sequence[PaperCard]) -> str:
    return _sha256_json(
        [card.model_dump(mode="json") for card in sorted(cards, key=lambda item: item.card_id)]
    )


def _configuration_sha256() -> str:
    return _sha256_json(
        {
            "schema_version": LEXICAL_INDEX_SCHEMA_VERSION,
            "tokenizer_version": LEXICAL_TOKENIZER_VERSION,
            "field_weights": dict(sorted(FIELD_WEIGHTS.items())),
            "bm25_k1": BM25_K1,
            "bm25_b": BM25_B,
            "eligible_review_statuses": sorted(item.value for item in _ELIGIBLE_REVIEW_STATUSES),
        }
    )


def _index_matches_current_corpus(
    index: PaperCardLexicalIndex,
    cards: Sequence[PaperCard],
) -> bool:
    corpus_sha256 = _corpus_sha256(cards)
    configuration_sha256 = _configuration_sha256()
    expected_documents = tuple(_index_card(card) for card in cards)
    return (
        index.index_id
        == _expected_index_id(
            corpus_sha256=corpus_sha256,
            configuration_sha256=configuration_sha256,
        )
        and index.corpus_sha256 == corpus_sha256
        and index.configuration_sha256 == configuration_sha256
        and index.document_count == len(expected_documents)
        and index.documents == expected_documents
    )


def _expected_index_id(*, corpus_sha256: str, configuration_sha256: str) -> str:
    return "paper_card_lexical_index_" + _sha256_json(
        {
            "schema_version": LEXICAL_INDEX_SCHEMA_VERSION,
            "tokenizer_version": LEXICAL_TOKENIZER_VERSION,
            "configuration_sha256": configuration_sha256,
            "corpus_sha256": corpus_sha256,
        }
    )


def _same_index_content(
    left: PaperCardLexicalIndex,
    right: PaperCardLexicalIndex,
) -> bool:
    return (
        left.index_id == right.index_id
        and left.corpus_sha256 == right.corpus_sha256
        and left.configuration_sha256 == right.configuration_sha256
        and left.document_count == right.document_count
        and left.documents == right.documents
    )


def _sha256_json(value: object) -> str:
    payload = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _contains_cjk(value: str) -> bool:
    return any("\u3400" <= character <= "\u9fff" for character in value)
