# Political Classifier — Long Document Scorer

This tool reads a document (a speech, article, report, etc.), splits it into sentences, and gives each sentence a political score across three dimensions:

| Dimension | Low score (0) | High score (10) |
|---|---|---|
| **Left–Right** | Far Left | Far Right |
| **Liberal–Illiberal** | Very Low Liberal Support | Very Strong Liberal |
| **Populist–Pluralist** | Strong Pluralist | Strong Populist |

Sentences that are not about politics at all are marked `NA` instead of being given a score.

Results are saved to a spreadsheet (`.csv` file) that you can open in Excel or Google Sheets.

---

## What you need before starting

- A computer running **macOS, Windows, or Linux**
- **Python 3.9 or later** — [download here](https://www.python.org/downloads/)  
  *(During installation on Windows, tick the "Add Python to PATH" box)*
- An internet connection the **first time** you run the script (it downloads the AI model, roughly 1.3 GB)

---

## Step 1 — Open a terminal

| System | How to open a terminal |
|---|---|
| **macOS** | Press `Cmd + Space`, type *Terminal*, press Enter |
| **Windows** | Press `Win + R`, type *cmd*, press Enter — or open *PowerShell* |
| **Linux** | Press `Ctrl + Alt + T` |

---

## Step 2 — Navigate to the project folder

Type the command below, replacing the path with wherever you saved this folder:

```
cd /path/to/classify_long-main
```

**Example on macOS/Linux:**
```
cd ~/Documents/classify_long-main
```

**Example on Windows:**
```
cd C:\Users\YourName\Documents\classify_long-main
```

---

## Step 3 — Set up the virtual environment (one-time only)

A virtual environment keeps the project's dependencies isolated from the rest of your system.

**Create the environment** (only needs to be done once):

```
python3 -m venv .venv
```

**Activate the environment** (do this every time you open a new terminal):

| System | Command |
|---|---|
| **macOS / Linux** | `source .venv/bin/activate` |
| **Windows (cmd)** | `.venv\Scripts\activate.bat` |
| **Windows (PowerShell)** | `.venv\Scripts\Activate.ps1` |

Your prompt will change to show `(.venv)` when the environment is active. To deactivate it later, run `deactivate`.

---

## Step 4 — Install dependencies (one-time only)

Run this command once to install the required Python libraries:

```
pip install -r requirements.txt
```

This may take a few minutes. You only need to do this once.

### Optional: PDF and Word document support

If you want to score **PDF files**, also run:
```
pip install pdfplumber
```

If you want to score **Word (.docx) files**, also run:
```
pip install python-docx
```

---

## Step 5 — Run the scorer

### Basic usage

```
python score_document.py path/to/your/file.txt
```

The results will be saved automatically as `your_file_scores.csv` in the same folder as your document.

### Supported file types

| File type | Extension |
|---|---|
| Plain text | `.txt` |
| Markdown | `.md` |
| Spreadsheet | `.csv` |
| PDF | `.pdf` *(requires `pdfplumber`)* |
| Word document | `.docx` *(requires `python-docx`)* |

### Examples

Score a plain text file:
```
python score_document.py documents/speech.txt
```

Score a PDF and save the results to a specific location:
```
python score_document.py documents/report.pdf --output results/report_scores.csv
```

Score a CSV file where the text is in a column called `"full_text"`:
```
python score_document.py data/articles.csv --text-column full_text
```

---

## Understanding the output

The output CSV file has one row per sentence and the following columns:

| Column | What it means |
|---|---|
| `uid` | A unique ID for each sentence, e.g. `speech_0042` |
| `sentence` | The sentence that was scored |
| `lr_score` | Left–Right score (0 = Far Left, 10 = Far Right, `NA` = not relevant) |
| `lr_interpretation` | Plain label, e.g. *Center Right* |
| `lr_confidence` | How confident the model is (0–1) |
| `lib_score` | Liberal–Illiberal score (0–10, `NA` = not relevant) |
| `lib_interpretation` | Plain label, e.g. *Strong Support* |
| `lib_confidence` | How confident the model is (0–1) |
| `pop_score` | Populist–Pluralist score (0 = Pluralist, 10 = Populist, `NA` = not relevant) |
| `pop_interpretation` | Plain label, e.g. *Populist* |
| `pop_confidence` | How confident the model is (0–1) |

---

## Troubleshooting

**"python: command not found"**  
Try `python3` instead of `python`.

**"No module named …"**  
Re-run `pip install -r requirements.txt`. If using Python 3 explicitly, try `pip3 install -r requirements.txt`.

**The first run is very slow**  
The AI model (~1.3 GB) is being downloaded and cached. Subsequent runs will be much faster.

**"Unsupported file type"**  
Check the file extension is one of `.txt`, `.md`, `.csv`, `.pdf`, `.docx`. You may also need to install the optional dependency shown in Step 3.

**Out-of-memory errors**  
The model requires roughly 4 GB of RAM. Close other applications and try again.
