# Sequential review procedure

Use a focused visual question per character:

“Compare [named character] in [result] with [authoritative reference]. What is the
highest-impact visible identity/design mismatch, if any, allowing the requested pose,
expression and lighting? Give its image location and evidence, preserved traits, and
uncertainty. Distinguish occlusion from a wrong design. No invented similarity percentage.”

When Claude is the executing agent, inspect through its image-capable Read tool directly.
When an external Claude CLI review is appropriate, an argument-array subprocess can use:
`claude -p --tools Read --permission-mode plan --output-format json <one question>`.
Only request the reads needed for this review. Inspect exit status, result and permission
denials before accepting it. This is a review, not a nested generation agent. Do not assume
Claude CLI authentication/billing matches the image tool's account.

Jev receives a state containing scene intent, allowed changes, reference feature observations,
confirmed result observations and explicit uncertainty/disputed claims. Image paths alone are
not visual evidence. Reuse an existing TypeSafe client; do not print credentials. The general
pattern is one Choice question with descriptive criteria:

- Priority: “Which supported remaining discrepancy most compromises character identity?”
  Options: supplied issue IDs, none, unknown.
- After correction: “Does the supplied evidence support keeping the corrected version?”
  Options: improved_without_supported_regression, regression_outweighs_gain, unknown.

Ask these in separate requests; the second uses fresh observations and the first result.
Avoid broad beauty scoring. Preserve returned probabilities as decision distributions,
not proof of calibrated visual fidelity. The actual SDK/API schema comes from live docs.

For a scene pair, check camera landmarks, character scale, costume/markings, prop ownership,
and the requested before/after action. A static pair cannot prove smooth motion or physics
through the unobserved interval. Record unverified findings, do not force a pass.
