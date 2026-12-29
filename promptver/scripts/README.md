# Scripts

## decompose_prompts_theme4.py

Decomposes Theme4 CSV prompts (single text block in column `new`) into structured components using **Azure OpenAI GPT-4o**, then saves a JSON file so consistency tests can run on real R/D/C/E/O components.

### Setup

1. Install optional dependency:
   ```bash
   pip install openai
   # or: pip install -e ".[decompose]"
   ```

2. Set your Azure OpenAI API key (required):
   ```bash
   set AZURE_OPENAI_API_KEY=<your-api-key>
   ```
   Also set (no defaults in the tool):
   - `AZURE_OPENAI_ENDPOINT`
   - `AZURE_OPENAI_DEPLOYMENT`
   - `AZURE_OPENAI_API_VERSION` (optional; code default `2024-12-01-preview`)

### Usage

```bash
# From project root
python scripts/decompose_prompts_theme4.py
# Writes tests/theme4_decomposed.json (all rows)

# First 20 rows only (for testing)
python scripts/decompose_prompts_theme4.py --limit 20

# Custom output path
python scripts/decompose_prompts_theme4.py --output path/to/out.json
```

### After running

Re-run the Theme4 consistency tests; they will use decomposed components when `tests/theme4_decomposed.json` exists:

```bash
pytest tests/unit/test_module3/test_consistency_theme4_csv.py -v -s
```

Tests in `TestTheme4DecomposedInconsistencyCheck` run only when the decomposed file is present and report metrics (TP/FP/TN/FN, recall, precision) against the `inconsistency` column.
