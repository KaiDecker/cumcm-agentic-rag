# ruff: noqa: RUF001
"""Deterministic, page-aware segmentation for extracted modeling papers."""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from dataclasses import dataclass, field
from hashlib import sha256

from cumcm_agent.ingestion.extraction_schemas import (
    PdfExtractionResult,
    PdfPageStatus,
)
from cumcm_agent.ingestion.segmentation_exceptions import NoReadablePaperTextError
from cumcm_agent.ingestion.segmentation_schemas import (
    PaperEvidenceChunk,
    PaperSection,
    PaperSectionType,
    PaperSegmentationMetrics,
    PaperSegmentationPolicy,
    PaperSegmentationResult,
    PaperTextFragment,
    SectionClassificationMethod,
)

_PAGE_NUMBER_RE = re.compile(
    r"^(?:第\s*)?[—–\-\s]*(?:\d{1,4}|[一二三四五六七八九十百]+)(?:\s*页)?[—–\-\s]*$"
)
_NUMBERED_HEADING_RE = re.compile(
    r"^(?P<prefix>"
    r"(?:第\s*[一二三四五六七八九十百零〇\d]+\s*章)"
    r"|(?:[一二三四五六七八九十百]+[、．.])"
    r"|(?:\d+(?:[.．]\d+){0,4}[、．.]?)"
    r")\s*(?P<title>\S.*)$"
)
_ABSTRACT_RE = re.compile(r"^[【\[]?\s*(?P<title>摘\s*要)\s*[】\]]?\s*[：:]?\s*(?P<body>.*)$")
_KEYWORDS_RE = re.compile(
    r"^[【\[]?\s*(?P<title>关\s*键\s*[词字])\s*[】\]]?\s*[：:]?\s*(?P<body>.*)$"
)
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[。！？；.!?;])")
_CJK_RE = re.compile(r"[\u3400-\u9fff]")
_SPACE_RE = re.compile(r"[ \t\u3000]+")


@dataclass(frozen=True)
class _Heading:
    display_title: str
    core_title: str
    level: int
    section_type: PaperSectionType
    trailing_body: str = ""


@dataclass(frozen=True)
class _TextUnit:
    page_number: int
    text: str
    is_heading: bool = False


@dataclass
class _SectionDraft:
    section_type: PaperSectionType
    title: str
    heading_level: int
    classification_method: SectionClassificationMethod
    units: list[_TextUnit] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class _ChunkDraft:
    units: tuple[_TextUnit, ...]
    overlap_from_previous: bool


@dataclass(frozen=True)
class _PreparedPages:
    pages: tuple[tuple[int, tuple[str, ...]], ...]
    source_character_count: int
    omitted_line_count: int
    repeated_margin_line_count: int
    repeated_margin_values: tuple[str, ...]


class PaperStructureSegmenter:
    """Convert page-aware PDF text into structural sections and evidence chunks."""

    def __init__(self, *, policy: PaperSegmentationPolicy | None = None) -> None:
        self.policy = policy or PaperSegmentationPolicy()

    def segment(self, extraction: PdfExtractionResult) -> PaperSegmentationResult:
        """Build one validated, deterministic segmentation artifact."""

        prepared = self._prepare_pages(extraction)
        if not prepared.pages:
            raise NoReadablePaperTextError(
                f"PDF extraction contains no readable text: {extraction.document_id}"
            )

        drafts, detected_heading_count = self._build_section_drafts(prepared.pages)
        if not drafts:
            raise NoReadablePaperTextError(
                f"PDF extraction contains no segmentable text: {extraction.document_id}"
            )

        sections: list[PaperSection] = []
        chunks: list[PaperEvidenceChunk] = []
        next_chunk_sequence = 1

        for section_sequence, draft in enumerate(drafts, start=1):
            section_id = self._section_id(extraction.document_id, section_sequence)
            chunk_drafts = self._chunk_section(draft)
            section_chunk_ids: list[str] = []

            for local_index, chunk_draft in enumerate(chunk_drafts, start=1):
                chunk_id = self._chunk_id(extraction.document_id, next_chunk_sequence)
                fragments = self._fragments_from_units(chunk_draft.units)
                text = "\n".join(fragment.text for fragment in fragments)
                chunk_warnings: list[str] = []
                if len(text) < self.policy.min_chunk_characters and len(chunk_drafts) > 1:
                    chunk_warnings.append(
                        "chunk is shorter than min_chunk_characters after boundary-preserving split"
                    )
                if local_index > 1 and chunk_draft.overlap_from_previous:
                    chunk_warnings.append("chunk repeats trailing context from the previous chunk")

                page_numbers = list(dict.fromkeys(fragment.page_number for fragment in fragments))
                chunks.append(
                    PaperEvidenceChunk(
                        chunk_id=chunk_id,
                        document_id=extraction.document_id,
                        sequence=next_chunk_sequence,
                        section_id=section_id,
                        section_type=draft.section_type,
                        section_title=draft.title,
                        heading_level=draft.heading_level,
                        page_start=min(page_numbers),
                        page_end=max(page_numbers),
                        page_numbers=page_numbers,
                        fragments=fragments,
                        text=text,
                        character_count=len(text),
                        content_sha256=sha256(text.encode("utf-8")).hexdigest(),
                        overlap_from_previous=chunk_draft.overlap_from_previous,
                        warnings=chunk_warnings,
                    )
                )
                section_chunk_ids.append(chunk_id)
                next_chunk_sequence += 1

            section_text = "\n".join(unit.text for unit in draft.units)
            page_numbers = [unit.page_number for unit in draft.units]
            sections.append(
                PaperSection(
                    section_id=section_id,
                    sequence=section_sequence,
                    section_type=draft.section_type,
                    title=draft.title,
                    heading_level=draft.heading_level,
                    classification_method=draft.classification_method,
                    page_start=min(page_numbers),
                    page_end=max(page_numbers),
                    chunk_ids=section_chunk_ids,
                    character_count=len(section_text),
                    warnings=draft.warnings,
                )
            )

        normalized_character_count = sum(
            len("\n".join(unit.text for unit in draft.units)) for draft in drafts
        )
        result_warnings: list[str] = []
        if detected_heading_count == 0:
            result_warnings.append(
                "no structural headings were recognized; content uses a fallback section"
            )
        if prepared.repeated_margin_line_count:
            result_warnings.append("repeated page-margin lines were removed before segmentation")
        if any(page.status is PdfPageStatus.SPARSE_TEXT for page in extraction.pages):
            result_warnings.append("source extraction contains sparse-text pages")

        return PaperSegmentationResult(
            document_id=extraction.document_id,
            source_file_sha256=extraction.source_file_sha256,
            source_extraction_sha256=self.extraction_sha256(extraction),
            policy=self.policy,
            metrics=PaperSegmentationMetrics(
                source_page_count=len(extraction.pages),
                readable_page_count=len(prepared.pages),
                omitted_line_count=prepared.omitted_line_count,
                repeated_margin_line_count=prepared.repeated_margin_line_count,
                detected_heading_count=detected_heading_count,
                section_count=len(sections),
                chunk_count=len(chunks),
                source_character_count=prepared.source_character_count,
                normalized_character_count=normalized_character_count,
                chunk_character_count=sum(chunk.character_count for chunk in chunks),
            ),
            sections=sections,
            chunks=chunks,
            warnings=result_warnings,
        )

    @staticmethod
    def extraction_sha256(extraction: PdfExtractionResult) -> str:
        """Return a stable digest of the validated source extraction artifact."""

        payload = json.dumps(
            extraction.model_dump(mode="json", exclude={"extracted_at"}),
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        return sha256(payload).hexdigest()

    def _prepare_pages(self, extraction: PdfExtractionResult) -> _PreparedPages:
        readable_statuses = {PdfPageStatus.TEXT}
        if self.policy.include_sparse_text_pages:
            readable_statuses.add(PdfPageStatus.SPARSE_TEXT)

        raw_pages: list[tuple[int, list[str]]] = []
        source_character_count = 0
        for page in extraction.pages:
            if page.status not in readable_statuses or not page.text:
                continue
            source_character_count += page.character_count
            raw_pages.append(
                (
                    page.page_number,
                    [self._normalize_line(line) for line in page.text.splitlines()],
                )
            )

        repeated_values = self._find_repeated_margin_lines(raw_pages)
        prepared_pages: list[tuple[int, tuple[str, ...]]] = []
        omitted_line_count = 0
        repeated_margin_line_count = 0

        for page_number, lines in raw_pages:
            retained: list[str] = []
            nonempty_indexes = [index for index, line in enumerate(lines) if line]
            margin_indexes = set(
                nonempty_indexes[: self.policy.repeated_margin_line_count]
                + nonempty_indexes[-self.policy.repeated_margin_line_count :]
            )
            for index, line in enumerate(lines):
                if not line:
                    retained.append("")
                    continue
                if _PAGE_NUMBER_RE.fullmatch(line):
                    omitted_line_count += 1
                    continue
                if index in margin_indexes and line in repeated_values:
                    omitted_line_count += 1
                    repeated_margin_line_count += 1
                    continue
                retained.append(line)

            if any(retained):
                prepared_pages.append((page_number, tuple(retained)))

        return _PreparedPages(
            pages=tuple(prepared_pages),
            source_character_count=source_character_count,
            omitted_line_count=omitted_line_count,
            repeated_margin_line_count=repeated_margin_line_count,
            repeated_margin_values=tuple(sorted(repeated_values)),
        )

    def _find_repeated_margin_lines(
        self,
        pages: list[tuple[int, list[str]]],
    ) -> set[str]:
        if len(pages) < self.policy.repeated_margin_min_pages:
            return set()

        appearances: Counter[str] = Counter()
        for _, lines in pages:
            nonempty = [line for line in lines if line]
            candidates = set(
                nonempty[: self.policy.repeated_margin_line_count]
                + nonempty[-self.policy.repeated_margin_line_count :]
            )
            for line in candidates:
                if len(line) <= self.policy.repeated_margin_max_characters:
                    appearances[line] += 1

        threshold = max(
            self.policy.repeated_margin_min_pages,
            math.ceil(len(pages) * self.policy.repeated_margin_min_ratio),
        )
        return {line for line, count in appearances.items() if count >= threshold}

    def _build_section_drafts(
        self,
        pages: tuple[tuple[int, tuple[str, ...]], ...],
    ) -> tuple[list[_SectionDraft], int]:
        drafts: list[_SectionDraft] = []
        current: _SectionDraft | None = None
        paragraph_lines: list[str] = []
        paragraph_page: int | None = None
        inherited_types: dict[int, PaperSectionType] = {}
        detected_heading_count = 0

        def flush_paragraph() -> None:
            nonlocal paragraph_lines, paragraph_page, current
            if not paragraph_lines or paragraph_page is None:
                paragraph_lines = []
                paragraph_page = None
                return
            text = self._join_wrapped_lines(paragraph_lines)
            if text:
                if current is None:
                    current = _SectionDraft(
                        section_type=PaperSectionType.OTHER,
                        title="Unclassified content",
                        heading_level=0,
                        classification_method=SectionClassificationMethod.FALLBACK,
                        warnings=["content appeared before any recognized heading"],
                    )
                    drafts.append(current)
                current.units.append(_TextUnit(page_number=paragraph_page, text=text))
            paragraph_lines = []
            paragraph_page = None

        for page_number, lines in pages:
            for line in lines:
                if not line:
                    flush_paragraph()
                    continue

                heading = self._detect_heading(line)
                if heading is not None:
                    flush_paragraph()
                    detected_heading_count += 1
                    inherited_types = {
                        level: inherited_type
                        for level, inherited_type in inherited_types.items()
                        if level < heading.level
                    }
                    section_type = heading.section_type
                    method = SectionClassificationMethod.RULE
                    if section_type is PaperSectionType.OTHER:
                        inherited = self._nearest_inherited_type(
                            inherited_types,
                            heading.level,
                        )
                        if inherited is not None:
                            section_type = inherited
                            method = SectionClassificationMethod.INHERITED
                        else:
                            method = SectionClassificationMethod.FALLBACK
                    elif heading.level > 0:
                        inherited_types[heading.level] = section_type

                    current = _SectionDraft(
                        section_type=section_type,
                        title=heading.display_title,
                        heading_level=heading.level,
                        classification_method=method,
                    )
                    current.units.append(
                        _TextUnit(
                            page_number=page_number,
                            text=heading.display_title,
                            is_heading=True,
                        )
                    )
                    if heading.trailing_body:
                        current.units.append(
                            _TextUnit(page_number=page_number, text=heading.trailing_body)
                        )
                    drafts.append(current)
                    continue

                if current is None and page_number == pages[0][0]:
                    flush_paragraph()
                    current = _SectionDraft(
                        section_type=PaperSectionType.TITLE,
                        title=line,
                        heading_level=0,
                        classification_method=SectionClassificationMethod.RULE,
                    )
                    current.units.append(
                        _TextUnit(page_number=page_number, text=line, is_heading=True)
                    )
                    drafts.append(current)
                    continue

                if paragraph_page is not None and paragraph_page != page_number:
                    flush_paragraph()
                paragraph_page = page_number
                paragraph_lines.append(line)

            flush_paragraph()

        flush_paragraph()
        return [draft for draft in drafts if draft.units], detected_heading_count

    def _detect_heading(self, line: str) -> _Heading | None:
        abstract_match = _ABSTRACT_RE.fullmatch(line)
        if abstract_match is not None:
            body = self._normalize_line(abstract_match.group("body"))
            return _Heading(
                display_title="摘要",
                core_title="摘要",
                level=0,
                section_type=PaperSectionType.ABSTRACT,
                trailing_body=body,
            )

        keywords_match = _KEYWORDS_RE.fullmatch(line)
        if keywords_match is not None:
            body = self._normalize_line(keywords_match.group("body"))
            return _Heading(
                display_title="关键词",
                core_title="关键词",
                level=0,
                section_type=PaperSectionType.KEYWORDS,
                trailing_body=body,
            )

        match = _NUMBERED_HEADING_RE.fullmatch(line)
        if match is not None:
            core_title = match.group("title").strip()
            prefix = match.group("prefix")
            section_type = self._classify_title(core_title)
            if self._looks_like_numbered_heading(prefix, core_title, section_type):
                level = self._heading_level(prefix)
                if (
                    section_type is PaperSectionType.OTHER
                    and re.fullmatch(r"\d+[、．.]?", prefix) is not None
                ):
                    level = 9
                return _Heading(
                    display_title=line,
                    core_title=core_title,
                    level=level,
                    section_type=section_type,
                )

        direct_type = self._classify_title(line)
        if direct_type is not PaperSectionType.OTHER and self._is_direct_heading(line):
            return _Heading(
                display_title=line,
                core_title=line,
                level=1,
                section_type=direct_type,
            )
        return None

    def _looks_like_numbered_heading(
        self,
        prefix: str,
        title: str,
        section_type: PaperSectionType,
    ) -> bool:
        if not self._looks_like_heading(title):
            return False
        if any(symbol in title for symbol in "=<>±×÷∑∏"):
            return False

        if section_type is PaperSectionType.OTHER:
            if not re.match(r"^[A-Za-z\u3400-\u9fff]", title):
                return False
            numeric = re.fullmatch(r"\d+[、．.]?", prefix)
            if numeric is not None and not _CJK_RE.match(title):
                return False
            if numeric is not None and any(character.isspace() for character in title):
                return False
        return True

    def _is_direct_heading(self, text: str) -> bool:
        if not self._looks_like_heading(text) or len(text) > 28:
            return False
        compact = re.sub(r"[\s的与和及、：:（）()\-—]", "", text)
        exact = {
            "摘要",
            "关键词",
            "关键字",
            "问题重述",
            "题目重述",
            "问题分析",
            "模型假设",
            "基本假设",
            "符号说明",
            "变量说明",
            "数据预处理",
            "模型建立",
            "模型建立求解",
            "模型求解",
            "结果分析",
            "模型检验",
            "模型验证",
            "敏感性分析",
            "模型评价",
            "模型改进推广",
            "结论",
            "总结",
            "参考文献",
            "附录",
            "引言",
            "绪论",
        }
        return compact in exact

    def _looks_like_heading(self, text: str) -> bool:
        if not text or len(text) > min(self.policy.max_heading_characters, 40):
            return False
        if any(mark in text for mark in "，。；！？"):
            return False
        if text.endswith((";", ":", "：", "?", "!")):
            return False
        return len(text.split()) <= 12 or _CJK_RE.search(text) is not None

    @staticmethod
    def _heading_level(prefix: str) -> int:
        if prefix.endswith(("）", ")")):
            return 9
        if prefix.startswith("第") or re.match(r"^[一二三四五六七八九十百]+", prefix):
            return 1
        numeric = re.match(r"^(\d+(?:[.．]\d+)*)", prefix)
        if numeric is None:
            return 1
        return min(numeric.group(1).replace("．", ".").count(".") + 1, 9)

    @staticmethod
    def _nearest_inherited_type(
        inherited_types: dict[int, PaperSectionType],
        level: int,
    ) -> PaperSectionType | None:
        candidates = [candidate for candidate in inherited_types if candidate < level]
        if not candidates:
            return None
        return inherited_types[max(candidates)]

    @staticmethod
    def _classify_title(title: str) -> PaperSectionType:
        compact = re.sub(r"[\s的与和及、：:（）()\-—]", "", title).lower()
        if "模型" in compact and ("问题" in compact or "建立" in compact):
            return PaperSectionType.MODEL_ESTABLISHMENT
        rules: tuple[tuple[PaperSectionType, tuple[str, ...]], ...] = (
            (PaperSectionType.ABSTRACT, ("摘要",)),
            (PaperSectionType.KEYWORDS, ("关键词", "关键字")),
            (PaperSectionType.REFERENCES, ("参考文献", "文献引用")),
            (PaperSectionType.APPENDIX, ("附录",)),
            (PaperSectionType.ASSUMPTIONS, ("模型假设", "基本假设", "问题假设")),
            (PaperSectionType.SYMBOLS, ("符号说明", "符号约定", "变量说明", "符号表")),
            (
                PaperSectionType.SENSITIVITY_ANALYSIS,
                ("敏感性分析", "灵敏度分析", "敏感度分析"),
            ),
            (
                PaperSectionType.MODEL_VALIDATION,
                (
                    "模型检验",
                    "模型验证",
                    "结果检验",
                    "检验分析",
                    "假设检验",
                    "稳健性检验",
                    "误差分析",
                ),
            ),
            (
                PaperSectionType.MODEL_EVALUATION,
                ("模型评价", "综合评价", "优缺点", "模型优点", "模型缺点", "模型改进", "模型推广"),
            ),
            (PaperSectionType.CONCLUSIONS, ("结论", "总结", "研究结论")),
            (
                PaperSectionType.DATA_PREPROCESSING,
                ("数据预处理", "数据处理", "数据清洗", "数据分析"),
            ),
            (
                PaperSectionType.PROBLEM_RESTATEMENT,
                ("问题重述", "题目重述", "问题描述", "任务重述"),
            ),
            (PaperSectionType.PROBLEM_ANALYSIS, ("问题分析", "任务分析")),
            (
                PaperSectionType.RESULTS_ANALYSIS,
                ("结果分析", "结果展示", "结果讨论", "结果与分析", "求解结果", "计算结果"),
            ),
            (
                PaperSectionType.MODEL_ESTABLISHMENT,
                ("模型建立", "建立模型", "模型构建", "建模思路", "模型设计", "数学模型"),
            ),
            (
                PaperSectionType.MODEL_SOLUTION,
                ("模型求解", "求解算法", "算法设计", "模型计算", "求解过程", "求解"),
            ),
            (
                PaperSectionType.INTRODUCTION,
                ("问题背景", "研究背景", "背景知识", "模型准备", "引言", "绪论", "背景介绍"),
            ),
        )
        for section_type, keywords in rules:
            if any(keyword in compact for keyword in keywords):
                return section_type
        return PaperSectionType.OTHER

    def _chunk_section(self, draft: _SectionDraft) -> tuple[_ChunkDraft, ...]:
        units = self._expand_oversized_units(draft.units)
        chunks: list[_ChunkDraft] = []
        cursor = 0
        previous_end = 0

        while cursor < len(units):
            group: list[_TextUnit] = []
            size = 0
            index = cursor
            while index < len(units):
                addition = len(units[index].text) + (1 if group else 0)
                if group and size + addition > self.policy.max_chunk_characters:
                    break
                group.append(units[index])
                size += addition
                index += 1

            if not group:
                group.append(units[cursor])
                index = cursor + 1

            chunks.append(
                _ChunkDraft(
                    units=tuple(group),
                    overlap_from_previous=cursor < previous_end,
                )
            )
            if index >= len(units):
                break

            next_cursor = index
            overlap_size = 0
            candidate = index - 1
            while candidate > cursor:
                unit = units[candidate]
                if unit.is_heading:
                    break
                addition = len(unit.text) + (1 if overlap_size else 0)
                if overlap_size and overlap_size + addition > self.policy.overlap_characters:
                    break
                overlap_size += addition
                next_cursor = candidate
                candidate -= 1
                if overlap_size >= self.policy.overlap_characters:
                    break

            previous_end = index
            cursor = max(cursor + 1, next_cursor)

        return tuple(chunks)

    def _expand_oversized_units(self, units: list[_TextUnit]) -> list[_TextUnit]:
        expanded: list[_TextUnit] = []
        for unit in units:
            if len(unit.text) <= self.policy.max_chunk_characters:
                expanded.append(unit)
                continue
            for piece_index, piece in enumerate(self._split_text(unit.text)):
                expanded.append(
                    _TextUnit(
                        page_number=unit.page_number,
                        text=piece,
                        is_heading=unit.is_heading and piece_index == 0,
                    )
                )
        return expanded

    def _split_text(self, text: str) -> tuple[str, ...]:
        sentences = [piece for piece in _SENTENCE_SPLIT_RE.split(text) if piece]
        pieces: list[str] = []
        buffer = ""
        for sentence in sentences:
            if len(sentence) > self.policy.max_chunk_characters:
                if buffer:
                    pieces.append(buffer)
                    buffer = ""
                pieces.extend(
                    sentence[start : start + self.policy.max_chunk_characters]
                    for start in range(0, len(sentence), self.policy.max_chunk_characters)
                )
                continue
            if buffer and len(buffer) + len(sentence) > self.policy.max_chunk_characters:
                pieces.append(buffer)
                buffer = sentence
            else:
                buffer += sentence
        if buffer:
            pieces.append(buffer)
        return tuple(piece.strip() for piece in pieces if piece.strip())

    @staticmethod
    def _fragments_from_units(units: tuple[_TextUnit, ...]) -> list[PaperTextFragment]:
        fragments: list[PaperTextFragment] = []
        page_number: int | None = None
        texts: list[str] = []

        def flush() -> None:
            nonlocal page_number, texts
            if page_number is None or not texts:
                return
            text = "\n".join(texts)
            fragments.append(
                PaperTextFragment(
                    page_number=page_number,
                    text=text,
                    character_count=len(text),
                )
            )
            page_number = None
            texts = []

        for unit in units:
            if page_number is not None and page_number != unit.page_number:
                flush()
            page_number = unit.page_number
            texts.append(unit.text)
        flush()
        return fragments

    @staticmethod
    def _normalize_line(line: str) -> str:
        return _SPACE_RE.sub(" ", line.replace("\x00", "")).strip()

    @staticmethod
    def _join_wrapped_lines(lines: list[str]) -> str:
        if not lines:
            return ""
        result = lines[0]
        for line in lines[1:]:
            if not line:
                continue
            previous = result[-1:] if result else ""
            current = line[:1]
            separator = " "
            if (
                _CJK_RE.fullmatch(previous)
                or _CJK_RE.fullmatch(current)
                or previous in "（《“‘【"
                or current in "，。；：！？、）】》”’"
            ):
                separator = ""
            result += separator + line
        return result.strip()

    @staticmethod
    def _section_id(document_id: str, sequence: int) -> str:
        suffix = document_id.removeprefix("document_")
        return f"section_{suffix}_{sequence:04d}"

    @staticmethod
    def _chunk_id(document_id: str, sequence: int) -> str:
        suffix = document_id.removeprefix("document_")
        return f"chunk_{suffix}_{sequence:04d}"
