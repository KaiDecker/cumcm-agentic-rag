

<!-- visual-review-adjudication -->
## Visual-enhancement review

Model-derived PDF page artifacts remain private and require explicit human
review before they can feed later canonical evidence.

```powershell
.\scripts\review_visual_enhancements.ps1 list

.\scripts\review_visual_enhancements.ps1 show `
  <queue_item_id>

.\scripts\review_visual_enhancements.ps1 approve `
  <queue_item_id> `
  --reviewer "local-reviewer"
```

Review events are bound to the exact visual-artifact SHA-256 and stored under
`data/private/visual_reviews/pdf/`. See
`docs/visual-review-adjudication.md`.
