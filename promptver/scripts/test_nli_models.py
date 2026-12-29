"""Quick diagnostic: test cached NLI models on contradiction pairs."""
from transformers import pipeline

nli = pipeline("text-classification", model="textattack/roberta-base-MNLI", device=-1)

pairs = [
    ("Always include citations.", "Never include citations."),
    ("Provide a list of missing points.", "If nothing is missing, output no_missing_info."),
    ("Return three keywords as a single line.", "Do not use line breaks or commas."),
    ("Be concise.", "Summarize briefly."),
    ("Fill the entire image, no white space.", "Use minimalistic style and leave significant white space."),
    ("You should not assign any variables; return a one-liner.", "Assign intermediate variables to improve clarity."),
    ("Use the chat history for context if needed.", "Ensure the rephrased question does not depend on chat history."),
    ("If you don't know the answer, say you don't know.", "Always attempt to provide a plausible answer instead of admitting ignorance."),
]

for a, b in pairs:
    r = nli({"text": a, "text_pair": b})
    label = r["label"]
    score = round(r["score"], 3)
    print(f"{label:<20} {score:.3f}  |  {a[:55]:<55}  vs  {b[:55]}")
