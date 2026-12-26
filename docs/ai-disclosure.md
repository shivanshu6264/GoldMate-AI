# Assistance and verification

OpenAI ChatGPT / Codex generated the initial implementation, tests, documentation and walkthrough from the assignment and screenshots supplied by Shivanshu Tiwari. The assistant ran the local API and tests, diagnosed the failures and applied corrections. The candidate supplied the real product screenshots. No claim of independent candidate authorship or personal code review is made here. Gemini is an optional runtime classifier and was tested with mocked responses only.

## A concrete incorrect output

The assistant's initial calculation used nearest rounding for the displayed weight:

    weight = (base / price).quantize(UNIT, rounding=ROUND_HALF_UP)

At ₹10 with a ₹9.71 simulated net amount and the screenshot price of ₹12,734.41/g, this displayed 0.0008 g. The supplied Buy screen displays 0.0007 g. The correction in goldmate/core.py was:

    weight = (base / price).quantize(UNIT, rounding=ROUND_DOWN)

The screenshot supports that display result. It cannot establish the provider's internal accounting. The regression case is tests.test_core.Rules.test_screenshot. Replacing ROUND_DOWN with ROUND_HALF_UP makes it fail.

## Another failure caught by a real prompt

The initial expression for abbreviated thousands matched the k in “1000 ka gold le lo mere liye”. Adding a word boundary after k preserved the shorthand check and stopped rejecting the Hinglish example. See tests.test_api.Demo.test_preview_only.

Both changes were made by the assistant. For the hiring team's requested personal comparison, the candidate still needs to document a change they personally made or evaluated, in their own words.
