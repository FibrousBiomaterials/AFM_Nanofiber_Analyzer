# AFM Nanofiber Analyzer

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![tests](https://github.com/FibrousBiomaterials/AFM_Nanofiber_Analyzer/actions/workflows/test.yml/badge.svg)](https://github.com/FibrousBiomaterials/AFM_Nanofiber_Analyzer/actions/workflows/test.yml)

![AFM Nanofiber Analyzer overview](assets/afm_symbol.png)

AFM Nanofiber Analyzer is a tkinter-based desktop toolkit for preprocessing
atomic force microscopy (AFM) height images and inspecting nanofiber morphology.
It provides a plugin launcher, a preprocessing pipeline, profile and histogram
tools, a fiber-tracking viewer for bundle files produced by the pipeline, and
an editor for correcting those results by hand.

It is intended for materials-science and polymer researchers — in particular
those studying cellulose and other nanofibers — who need consistent,
reproducible morphological measurements (length, height, endpoint and kink
counts, and kink angles) from large numbers of AFM scans. General-purpose scanning-probe
software is well suited to image-level visualization and leveling but does not
provide the fiber-centric skeleton tracing, kink detection, and grouped
statistical comparison of nanofiber heights that this workflow targets; AFM Nanofiber Analyzer fills
that gap with a documented, reproducible pipeline and a stable data format.

## For reviewers

The repository holds more documentation than a review needs. The items of a
software review are found here:

- **Paper:** [paper.md](paper.md), with its references in
  [paper.bib](paper.bib) and its AI usage disclosure.
- **Installation:** [Installation and Usage](#installation-and-usage).
- **Example usage:** the notebook
  [docs/manual/notebooks/quickstart.ipynb](docs/manual/notebooks/quickstart.ipynb)
  and the user manual [docs/manual/overview.md](docs/manual/overview.md).
- **Functionality:** [GUI Tools](#gui-tools) and
  [Analysis Pipeline](#analysis-pipeline), which includes the command line.
- **Automated tests:** [Running tests](#running-tests).
- **Community guidelines:** [CONTRIBUTING.md](CONTRIBUTING.md) and
  [Getting Help and Support](#getting-help-and-support).

The documents that explain the algorithms
([docs/algorithms.md](docs/algorithms.md),
[docs/gui04_measurements.md](docs/gui04_measurements.md),
[docs/gui03_statistics.md](docs/gui03_statistics.md)) and the evaluation on
test data ([docs/validation.md](docs/validation.md)) are references for checking
a number against the code that computes it; they need not be read in full.

## Demo

![The four GUI plugins: (a) Image Preprocessor, (b) Plot Profiler, (c) Fiber Morphology Statistics, and (d) Fiber Tracker.](figures/guis.png)

- **(a) Image Preprocessor** runs an AFM height image through background
  calibration, segmentation, and skeletonization, showing the original,
  calibrated, binarized, and skeletonized stages with detected kink points
  overlaid.
- **(b) Plot Profiler** extracts a height profile along a line placed
  interactively on the height map.
- **(c) Fiber Morphology Statistics** shows the distribution of height, contour
  length, straightness, curvature, or kink density for one sample
  group or compares it between user-defined groups, per skeleton pixel, per
  fiber, or per image, and reports per-group statistics.
- **(d) Fiber Tracker** lists the per-fiber quantities the Fiber Morphology
  Statistics can plot — length, median and maximum height, straightness,
  curvature and kink density — plus endpoint and kink counts, and locates each
  fiber in the full scan.

The optional machine-learning tools (GUI07–GUI10) are not shown here; see
GUI Tools below.

## Installation and Usage

Before running the helper scripts, install one of the following Python
distributions:

- Python 3.11 or later from <https://www.python.org/>
- Anaconda or Miniconda from <https://www.anaconda.com/download> or
  <https://docs.conda.io/en/latest/miniconda.html>

### Recommended: use a dedicated venv

Clone the repository, move into the project root, and run the venv launcher for
your operating system. This is the recommended setup because it keeps AFM
Nanofiber Analyzer dependencies separate from packages already installed in
Anaconda or other Python environments.

```powershell
git clone https://github.com/FibrousBiomaterials/AFM_Nanofiber_Analyzer.git
cd AFM_Nanofiber_Analyzer
```

Windows:

```powershell
.\run_venv.bat
```

macOS or Linux:

```bash
chmod +x run_venv.sh
./run_venv.sh
```

`run_venv` is an idempotent launcher that handles both setup and startup. The first run creates the `.venv`,
upgrades `pip`, and installs the project in editable mode (`pip install -e .`),
so all dependencies come from `pyproject.toml` (the single source of truth). It then starts
`Main.py`, and every later run detects the completed setup and launches straight
from that `.venv` without reinstalling. If `.venv` is later damaged — for
example, files are deleted by accident — the next run repairs it automatically:
a missing interpreter triggers a clean rebuild (the broken `.venv` is removed
first), and a missing setup marker triggers a reinstall. This quick check is
file-existence only, so it does not slow a healthy launch; if a subtler breakage
slips past it, delete the `.venv` folder and run the launcher again to force a
full rebuild. Developers and reviewers can reproduce
the same setup without the launcher using the editable-install commands below;
for an exact, pinned version set, install `requirements.lock.txt` instead (see
Dependencies below).

The launcher also installs the optional file-format converter used by GUI00
(Format Converter) and `cli.py convert` (`pip install -e ".[convert]"`, which
adds the `gwyddionpy-converter` package). Prebuilt converters exist only for
Windows x86_64, Linux x86_64 and macOS; elsewhere that step reports the failure
and setup completes without GUI00. A `.venv` set up before the launcher had
this step runs it once on its next start.

### Anaconda or Miniconda

Starting the application directly from an existing Anaconda `base` environment
is not recommended. Pre-installed binary packages such as NumPy, Matplotlib,
SciPy, and scikit-image may conflict with the versions required by this
application.

If you need to use Anaconda or Miniconda, use the conda launcher. Like
`run_venv`, it is a single, idempotent launcher: the first run creates a
dedicated prefix environment under `.conda-env/` in the project folder and
installs the package into it, and every later run launches the application from
that environment instead of modifying `base`. It self-repairs the same way as
`run_venv`: a missing env interpreter triggers a clean rebuild of `.conda-env`,
and a missing setup marker triggers a reinstall; delete the `.conda-env` folder
and rerun to force a full rebuild. It installs the optional GUI00 converter the
same way as `run_venv`.

Windows:

```powershell
.\run_conda.bat
```

macOS or Linux:

```bash
chmod +x run_conda.sh
./run_conda.sh
```

### Localization

The graphical interface uses Python's `gettext` system for operational UI
strings such as menus, buttons, dialogs, status messages, and tooltips.
Translation catalogs are stored under `locale/`, and the launcher provides the
language selector. The selected catalog directory name is saved in
`.lang_preference`; English is used by default when no saved selection exists.

Scientific and reproducibility-oriented strings, including plot titles, axis
labels, CSV headers, exported result labels, data keys, and units, are kept in
English so analysis outputs remain consistent across languages.

To refresh translation catalogs after editing user-facing strings or plugin
descriptions, run:

```powershell
python prepare_translate_catalogs.py
```

This script extracts gettext messages, adds launcher descriptions from
`PLUGIN_INFO["description"]`, updates the catalogs, removes obsolete
`#~` entries, and compiles the catalogs to `.mo`. It does not fill `msgstr`
values automatically. Commit or back up catalogs first if you need to keep old
obsolete translations for reference.

Do not add `\n` in the middle of a translated sentence only to tune visual line
wrapping. Different languages wrap at different positions, so the UI should
handle wrapping. Use explicit line breaks only when the text needs a meaningful
paragraph or line break in the interface.

After editing `messages.po`, review any `#, fuzzy` entries before distribution.
Fuzzy entries are provisional Babel matches; confirm that the `msgid` and
`msgstr` meanings match and that placeholders such as `{path}`, `%s`, `%d`, and
`\n` are preserved. Remove the `#, fuzzy` line only after the translation is
confirmed. Then compile the catalogs:

```powershell
pybabel compile -d locale
```

The compiled `.mo` files are version-controlled so that fresh clones get
working translations without installing Babel. Commit the regenerated `.mo`
files together with the edited `.po` files; the test suite fails when a
`.mo` file is stale relative to its `.po` source.

When many `msgstr` values are empty, a coding assistant can draft them. Point
it at one catalog and language and constrain it, for example:

> Fill in the <language> translation for every `msgid` whose `msgstr ""` is
> empty in `locale/<Language>/LC_MESSAGES/messages.po`. Do not change `msgid`,
> comment lines, already-filled `msgstr` values, the file structure, header
> fields, or `#~` obsolete entries. An entry whose `msgstr ""` is followed by
> translated continuation lines is not empty—leave it unchanged. For `#, fuzzy`
> entries, check the meaning, placeholders (`{path}`, `%s`, `%d`), and line
> breaks, fix the `msgstr` if needed, then delete the `#, fuzzy` line. Preserve
> placeholders and any required `\n`, and match the information content of the
> `msgid`; do not insert `\n` only to tune visual wrapping. List any entries you
> were unsure about so a maintainer can confirm them in the running GUI.

Always confirm AI-drafted translations in the GUI before distribution, then
compile the catalogs as shown above.

### Manual setup from source

```powershell
git clone https://github.com/FibrousBiomaterials/AFM_Nanofiber_Analyzer.git
cd AFM_Nanofiber_Analyzer

py -3.12 -m venv .venv
.\.venv\Scripts\activate

python -m pip install -U pip
python -m pip install -r requirements.txt

python Main.py
```

### Editable install for development (pip)

The project ships a `pyproject.toml` for development installs. Installing in
editable mode declares all runtime dependencies and makes the analysis package
`afm_nanofiber_analyzer` importable; adding `[dev]` also installs the
development tools (pytest, pytest-xdist, Babel, and ruff). The launcher and the
CLI run from the checkout:

```powershell
python -m pip install -e ".[dev]"

python Main.py                        # launcher GUI
python cli.py process data\*.txt      # batch pipeline
```

`pip install` installs only the analysis package `afm_nanofiber_analyzer`, so
an install without `-e` serves Python code outside the checkout, such as a
Jupyter notebook (`from afm_nanofiber_analyzer import bg_calibrator`); the GUIs
and the CLI are not installed. End-user distribution of the GUIs remains the
PyInstaller bundle described below. An example notebook that analyzes and
measures the bundled scans from Python is described in
[docs/manual/overview.md](docs/manual/overview.md).

### Build a standalone Windows bundle

For a reproducible bundle, provision the build environment from the
test-verified lock file so the shipped binary embeds the same dependency
versions the test suite passed against:

```powershell
python -m pip install -r requirements.lock.txt
```

Install PyInstaller before running the build script (it is not part of the
runtime dependencies and is not recorded in the lock file):

```powershell
python -m pip install pyinstaller
```

```powershell
python build.py
```

The build script generates a PyInstaller bundle under `dist/Main/` and copies
the plugin/resource folders needed by the launcher. Distribute the entire
`dist/Main/` folder, not only `Main.exe`.

The bundle does not contain the GUI00 converter: it is a GPL-licensed program
that carries its own set of third-party libraries, so it is installed with pip
instead (see Dependencies). In the bundle, GUI00 reports the converter as
missing unless the `GWYDDIONPY_CONVERT` environment variable names a
`gwyconvert` executable.

## Dependencies

- Python 3.11 or later
- Windows is the primary target platform

Runtime dependencies are declared in `pyproject.toml`, the single source of
truth. The `run_venv` / `run_conda` launchers and the editable install resolve
them automatically, so installing dependencies by hand is not normally
necessary. `requirements.txt` is a generated convenience copy used by the
manual setup path and can be refreshed with `check.py`. PyInstaller is used
only for standalone builds and is installed separately when building a
distribution.

The machine-learning tools (ML Model Trainer and ML Model Compare) need extra,
**optional** packages listed in `requirements-ml.txt`. The classical pipeline
never imports them, so install them only to train or apply an ML model:

```powershell
python -m pip install -r requirements.txt -r requirements-ml.txt
```

These packages (`scikit-learn`, `skl2onnx`, `onnxruntime`, and a `protobuf < 6`
pin) are intentionally kept out of `requirements.txt`, so `check.py` excludes
the ML modules that import them from its base-dependency scan. They are also
available as the `ml` optional-dependency group in `pyproject.toml`
(`pip install .[ml]`).

The optional `convert` dependency (`gwyddionpy-converter`) supplies
`gwyconvert`, the program that runs Gwyddion's file readers for GUI00 and
`cli.py convert`. It is GPL-2.0-or-later, runs as a separate process, and is
never bundled into the standalone build. The launchers install it; otherwise
install it with `python -m pip install -e ".[convert]"` from a source checkout.

`tkinterdnd2` (MIT) lets files and folders be dropped onto the Thumbnail
Viewer (GUI05). It ships the tkdnd library for Windows, Linux and macOS; when
the package or that library cannot be loaded, GUI05 opens without drag and
drop and its "Add Folder" and "Add Files" buttons still work. Dropping has
been checked on Windows only.

For an exact, reproducible environment, `requirements.lock.txt` records a
test-verified snapshot of all package versions:

```powershell
python -m pip install -r requirements.lock.txt
```

The lock file header records the Python version and operating system on which
the snapshot was tested. Use it on a matching environment; on other supported
Python versions or operating systems, install from `pyproject.toml` or the
loose `requirements.txt` so pip can select compatible wheels.

`check.py` also checks dependency consistency and re-pins the lock file; see
the Development Utilities section for its `--verify` and `--pin` modes.

## GUI Tools

### Format Converter — `guis/GUI00_Format_Converter.py`

Convert AFM files in formats this software cannot read into Gwyddion `.gwy`
files, which GUI01 then analyzes. Select a folder: every file directly inside
it whose extension is not one the software already reads (`.txt`, `.csv`,
`.gwy`) or writes (`.b2z`, `.json`, `.npy`) is converted, through Gwyddion's
own file readers, into `<original file name>_converted.gwy` in the same
folder, so `scan.ssp` becomes `scan.ssp_converted.gwy`. The suffix keeps the
converted file apart from a text export of the same scan kept in the same
folder: instruments name those after the raw file (`scan.ssp.txt`), and GUI01
names a bundle after its input less only the last extension, so a plain
`scan.ssp.gwy` would be analyzed into the same `scan.ssp.b2z`. Files whose
`.gwy` already exists are skipped, so a folder can be converted again after new
scans are added. The table shows each file's outcome and the Gwyddion module
that read it. "Open in GUI01" opens the folder in Image Preprocessor, which
lists every `.txt` and `.gwy` file directly inside it; it is unavailable while
no folder is selected and while a conversion runs. The manual page is
[docs/manual/gui00_format_converter.md](docs/manual/gui00_format_converter.md).

### Image Preprocessor — `guis/GUI01_Image_Preprocessor.py`

![Image Preprocessor window: file list with per-file scale, and the original, calibrated, binarized, and skeletonized stages with kink points overlaid.](figures/gui01.png)

Load AFM `.txt` exports or native Gwyddion `.gwy` files, run background
calibration, segmentation, skeletonization, and kink-related feature
extraction, then save a `.b2z` bundle and a parameter JSON file. Each file
carries its own physical scan size (auto-filled from the input, or set per file
by editing the X/Y cells in the file table — including paste from a spreadsheet
— via the batch scale fields, or from a CSV manifest), stored in the bundle for
reproducible length measurements.

The full description is in the Details section of [docs/manual/gui01_image_preprocessor.md](docs/manual/gui01_image_preprocessor.md#details).

### Plot Profiler — `guis/GUI02_PlotProfiler.py`

![Plot Profiler window: a line placed on the AFM height map and the extracted height profile alongside it.](figures/gui02.png)

Load raw, calibrated, or bundled AFM height data and interactively extract
height profiles along selected line segments. The scale defaults to the
recorded (`.b2z`), header (text/CSV), or channel-extent (`.gwy`) scan size so
profile distances are reproducible. Each profile sample takes the value of the
pixel that contains it (nearest neighbour), so the heights of a profile are
pixel values, never values interpolated between pixels. The line width is an
odd number of pixels, so one sample lies on the line and the others whole pixels
to either side; with a line width above one, the samples across the line are
combined by the selected aggregation (max, min, or mean), leaving out the
samples that lie beyond the image edge. The manual page is
[docs/manual/gui02_plot_profiler.md](docs/manual/gui02_plot_profiler.md).

### Fiber Morphology Statistics — `guis/GUI03_Fiber_Morphology_Statistics.py`

![Fiber Morphology Statistics window: two sample groups with their height distributions and summary statistics, and the calibrated image of the selected bundle under the group list.](figures/gui03.png)

Compare the distribution of one morphological quantity across user-defined
groups of inputs. The inputs are GUI01's `.b2z` bundles, registered file by file
in a group with "Add Files" (the dialog takes several files at once). A group
stands for one specimen, and its bundles are aggregated together. The registered
files are listed, and selecting a file row shows that bundle's calibrated height
image under the list. Dragging a file row onto another group moves it there;
several rows selected with Shift or Ctrl move together, and "Move to Group" in
the right-click menu does the same. When the list changes after a result was
produced, a note beside the run button says that it has to be created again.
Unless the checkbox is cleared, the exclusions saved in the Fiber Tracker are
applied from each bundle's `_excluded.json` sidecar, and the log reports how
many fibers each group lost. "Apply connection" does the same for fiber
connection: a bundle whose `_connect.json` sidecar was written by the Fiber
Tracker is measured as the whole fibrils shown there rather than as skeleton
fragments, and the log reports how many bundles in each group carried those
settings. Connection settings are per bundle, so a group can be curated one
bundle at a time; the count is what makes a partially curated group visible.

The full description is in the Details section of [docs/manual/gui03_fiber_morphology_statistics.md](docs/manual/gui03_fiber_morphology_statistics.md#details).

### Fiber Tracker — `guis/GUI04_Tracking_fiber.py`

![Fiber Tracker window: per-fiber statistics table beside the full AFM overview with the selected fiber highlighted.](figures/gui04.png)

Open a `.b2z` bundle — with "Open File", or from GUI01's "Open in GUI04" — to
rebuild tracked `Fiber` objects, inspect individual fibers, export plots, and
export fiber statistics and height profiles to CSV. One bundle is open at a time, and the window
title names it.

The full description is in the Details section of [docs/manual/gui04_fiber_tracker.md](docs/manual/gui04_fiber_tracker.md#details).

### Thumbnail Viewer — `guis/GUI05_Thumbnail_Viewer.py`

Show the background-corrected height images (`calibrated`) of many `.b2z`
bundles side by side as thumbnails, and save the gallery as A4 sheets. Bundles
are added with "Add Folder" (the bundles directly inside the folder, as in
GUI01), with "Add Files", or by dropping files and folders onto the
gallery. A bundle already in the gallery is skipped, a dropped file that is not
a `.b2z` is ignored, and a file that cannot be read is listed below the pages
with the reason instead of stopping the others. The window writes nothing to
the bundles and deletes no file: "Delete" and "Delete All" only take tiles out
of the window.

The full description is in the Details section of [docs/manual/gui05_thumbnail_viewer.md](docs/manual/gui05_thumbnail_viewer.md#details).

### Bundle Editor — `guis/GUI06_Bundle_Editor.py`

Correct an analysis by hand where the algorithms get it wrong. The window
opens one `.b2z` bundle written by GUI01, draws the result of every analysis
stage as layers over one another, lets the ridge mask, the binarized image,
the skeleton and the kinks be edited, runs the stages again on the edited
results, and saves the outcome as a new bundle that records that a person
changed it. The bundle the analysis wrote is never overwritten.

The full description is in the Details section of [docs/manual/gui06_bundle_editor.md](docs/manual/gui06_bundle_editor.md#details).

### Machine-learning tools (optional, experimental)

The ML Model Trainer and ML Model Compare are an **optional, experimental**
addition. The classical preprocessing pipeline (GUI01–GUI04 and `cli.py`) runs
without any machine-learning dependency; the ML tools inspect binarization as a
learnable pixel-classification step -- and background correction as either
a mask-classification or a surface-regression step -- and stay fully opt-in.

#### ML Model Trainer — `guis/GUI07_ML_Model_Trainer.py`

Build a per-pixel training dataset from `.b2z` bundles, cross-validate a
decision-tree model, and export it as a model file whose extension encodes the
task (`.afmb` / `.afmm` / `.afms`). Three tasks are selectable: binarization,
background fiber-candidate mask, and background-surface regression. The two
background tasks are the alternative background-correction approaches, kept
side by side so they can be compared; both read the raw height image, so their
bundles need the optional `original` key (written with `save_original`) or the
raw input file beside the bundle. Part of the optional, experimental
machine-learning workflow; the ML dependencies (see Dependencies) are loaded
only when a training run starts.

#### ML Model Compare — `guis/GUI08_ML_Model_Compare.py`

Apply a trained model to `.b2z` bundles and compare it against the classical
result in a 2x3 panel grid: the input and the difference on the left, each
side's raw stage output in the middle, and each side's integrated result on the
right. Binarization and background-mask models are scored mask-to-mask with
Dice at both stages; a background-surface model is scored in nanometers against
the surface the pipeline subtracted, with both corrected images shown side by
side. Use it to judge whether a model is worth integrating before adding it to
the preprocessing pipeline.

#### ML Connect Annotator — `guis/GUI09_ML_Connect_Annotator.py`

Review fiber-connection candidates in a `.b2z` bundle and record which fragment
ends belong to the same fibril. Click a candidate to cycle its verdict, add a
connection the proposals missed, and save the judgements to a
`<stem>_connect_labels.json` sidecar beside the bundle; the bundle itself is
never modified. Unlike the pixel models, these labels cannot be distilled from
the pipeline -- no rule in it knows which fragments form one fibril -- so this
human review is what trains the connection model.

#### ML Mask Annotator — `guis/GUI10_ML_Mask_Annotator.py`

Correct the pipeline mask the ML Model Trainer would otherwise train on, for
the binarization or background fiber-candidate task. Brush pixels to fiber or
to background, on the mask alone or over the height image, compare the result
against the pipeline's own mask in the three previews, and save to a
`<stem>_mask_labels.b2z` sidecar beside the bundle; the bundle itself is never
modified. Only the pixels that end up differing from the pipeline's mask are
stored, so a corrected pixel stays distinguishable from one the pipeline
happened to get right. A model distilled from the pipeline alone can imitate it
but not beat it; selecting `expert_corrected` as the trainer's label source is
what lifts that ceiling.

## Supported Input Formats

`afm_nanofiber_analyzer/afm_io.py` loads text/CSV height exports and auto-detects the header
length, column count, delimiter, and encoding (UTF-8, cp932/Shift-JIS, latin-1
fallback), so no import settings are required. Two layouts are recognized
(the multi-column delimiter, comma or whitespace/tab, is auto-detected):

| Layout | Typical source | Description |
|---|---|---|
| Multi-column | Shimadzu SPM-9600 | Comma-separated values, one row per scan line. Non-square scans are supported. |
| Multi-column | Gwyddion "Export Text" | Whitespace/tab-separated matrix with a localized `# Width` / `# Height` / `# Value units` comment header. See below. |
| Single-column | Bruker NanoScope | Text header lines (e.g. `Height(nm)`) followed by one value per line. The value count must be a perfect square; the data is reshaped to `(s, s)`. |

Height arrays are returned in nanometers. Files without a recognized value-unit
header are assumed to already contain nm values; Gwyddion Export Text files
that declare a supported length unit are converted to nm. A Shimadzu
`[DATA Unit(...)]` line and a single-column label such as Bruker's
`Height(nm)` are read the same way, and a file whose header declares a unit
that is not a length (for example a phase channel in `deg`) is refused.
Length units are read in any case as meters, millimeters, micrometers (also
`um` and `micron`), nanometers, picometers and angstroms, written as symbols or
spelled out; no other prefix is read, so `MM` is a millimeter. The physical scan
size is read from the input when present (Shimadzu `SizeX` / `SizeY`,
Gwyddion `# Width` / `# Height`, or native `.gwy` channel extents) and stored
in the bundle as the spatial calibration. Inputs without a recorded scan size
(e.g. bare Bruker NanoScope exports) take it from the GUI/CLI instead.

Representative inputs are bundled in `testdata/`: `TunicateACTOCCNF.txt` and
`_20250318-164122_T.ssp .txt` (multi-column scans), `NDTOC250306.000.txt`
(single-column Bruker export), `_20250318-164122_T.ssp_gwyddion_ja.txt` and
`_20250318-164122_T.ssp_gwyddion_en.txt` (Gwyddion Export Text), and
`_20250318-164122_T.ssp.gwy` (native `.gwy`).

These example AFM datasets were acquired experimentally by the project authors
and are included as reproducible example inputs. The authors confirm that they
have permission to redistribute these datasets.

### Other instruments via Gwyddion

Files from instruments without a layout above (Asylum Research, JPK, Park
Systems, Nanonis, Olympus, …) are supported through
[Gwyddion](http://gwyddion.net/), the free SPM toolkit that reads 100+ native
formats. There are three routes:

**Native `.gwy` files (recommended).** Gwyddion's own `.gwy` files are read
directly, with no manual export step: select a `.gwy` in GUI01 (batch folder),
GUI02 (Plot Profiler), or `cli.py process`, exactly like a text scan. A `.gwy`
container holds several channels (topography, phase, amplitude, …); the
topography/height channel is auto-selected, and you can override it by id or
title — a dropdown appears in GUI02 for a multi-channel file it opens, and
`cli.py process` accepts `--channel <id|name>`. Length-valued channels are
converted from their SI unit to nm and the scan size is read from the channel
extents, in the channel's lateral unit. When a file holds no channel with a
length unit, GUI01, GUI02 and `cli.py process` refuse it rather than analyze
whichever channel the automatic choice falls back to, unless a channel is named
with `--channel`.
An explicitly selected non-length channel is passed through in its native
values; it is not suitable for workflows or labels that assume height in nm.
Reading `.gwy` requires the lightweight, pure-Python `gwyfile` package (a
declared dependency); it is imported lazily, so text-only workflows never
load it.

**Batch conversion to `.gwy` (GUI00 or `cli.py convert`).** Vendor files can be
converted into `.gwy` files without opening Gwyddion: GUI00 (Format Converter)
and `cli.py convert` run Gwyddion's file readers through the `gwyconvert`
program of the optional `convert` dependency, whose package contains the
Gwyddion libraries it needs. The resulting `.gwy` files are then read as
above.

```powershell
python cli.py convert raw_scans\
```

`convert` takes folders or files, converts every file except `.txt`, `.csv`,
`.gwy`, `.b2z`, `.json` and `.npy` into `<original file name>_converted.gwy`
beside it,
skips inputs whose `.gwy` already exists, and exits with a non-zero code when
any file could not be converted.

**Export Text (`.txt`).** Alternatively, in Gwyddion open the file, then
**File > Save As** and choose **"Export Text"** (a plain-text data matrix),
which this loader reads as `.txt`. Gwyddion writes the matrix in SI units
(meters) with a small comment header recording the scan size and value unit;
both are normalized automatically (heights to nm, sizes to µm). The header keys
are written in Gwyddion's UI language — English (`# Width`/`# Height`/`# Value
units`) and their Japanese-localized equivalents are both recognized, because
keys are parsed from the value structure rather than the translated words. Keep the
informational header enabled on export so the scan size is preserved; otherwise
set it in the GUI/CLI. Bruker `.spm` binaries can likewise be exported to text
from NanoScope and read via the single-column layout above.

The background calibrator (`BGCalibrator` in `afm_nanofiber_analyzer/bg_calibrator.py`)
implements general line-scan AFM background correction and is applied to both
formats. It was developed on Shimadzu SPM-9600 scans and was historically
named `BG_Calibrator_shimadzu`; that import path and class name remain
available through a compatibility shim.

## Analysis Pipeline

![Shared preprocessing and analysis workflow: AFM height input, the GUI01 preprocessing stages, the `.b2z` bundle, and the downstream GUI analyses.](figures/pipeline.png)

Text and CSV exports are read by `afm_io.load_afm_text()`, native Gwyddion files
by `gwy_io.load_gwy_image()`. Both feed `afm_nanofiber_analyzer.pipeline.process_file` — the code
path shared by GUI01 and `cli.py` — which applies `BGCalibrator`, `Segmenter`,
`Skeletonizer`, and `KinkDetector` in that order and writes one
`<input_stem>.b2z` compressed TreeStore bundle and one
`<input_stem>_param.json` per input. The Plot Profiler (GUI02), Fiber Morphology
Statistics (GUI03), Fiber Tracker (GUI04), and Thumbnail Viewer (GUI05) then
read those bundles. The Bundle Editor (GUI06) opens one bundle and saves a
copy corrected by hand, which the same tools read.

The preprocessing parameters are stored in the generated
`<input_stem>_param.json` file. They cover background calibration, segmentation,
skeletonization, and kink detection settings, including options such as
background method, threshold values, branch pruning length, and kink angle
threshold.

### Command-line batch processing

The same pipeline can be run without the GUI through `cli.py`, which calls
`afm_nanofiber_analyzer.pipeline.process_file` — the identical code path used by GUI01 — so CLI
and GUI analysis arrays and parameters match for the same input and settings.
Run-specific provenance such as `created_utc` naturally differs. This supports
scripted batch runs and reproducible analyses.

```powershell
# Print the default analysis parameters as an editable JSON template.
python cli.py show-params > my_param.json

# Process files with default or customized parameters.
python cli.py process testdata\TunicateACTOCCNF.txt
python cli.py process scan.txt --params my_param.json --output-dir results --overwrite
```

`process` writes one `.b2z` bundle and one `_param.json` per input, next to
the input file unless `--output-dir` is given. Inputs whose outputs already
exist are skipped unless `--overwrite` is passed. `--save-original` embeds the
raw height image in the bundle under the `original` key. With `--strict`,
unknown keys in the `--params` file are an error instead of being ignored,
which catches typos that would otherwise silently fall back to defaults.
`--format` forces the input text layout (`multi-column` or `single-column`)
when auto-detection would lock onto a numeric header block; the resolved
layout is always recorded in the bundle metadata (`input_format`) for audit.
`--scale-um` records the physical scan size (X / width, in micrometers) in the
bundle, overriding the value read from the instrument header; when omitted, the
header scan size is used if present, otherwise no scan size is stored. It is
applied to both axes unless `--scale-y-um` records a different Y (height) size
for a rectangular scan. Because the scan size travels per file, a folder mixing
scans of different sizes is processed correctly without one batch-wide value.

### Validating bundles

The `.b2z` contract (required keys, array shapes, mask values, kink-angle
units, format version) is defined in code by `afm_nanofiber_analyzer/bundle_schema.py`. The
pipeline validates every bundle before saving and the measurement layer
validates at load time; `validate` runs the same checks on demand:

```powershell
python cli.py validate results\*.b2z
```

Each bundle is reported as `OK` (with format version, image size in pixels (rows × columns), kink count,
and provenance status) or `INVALID` with the specific contract violations.
The exit code is non-zero when any bundle fails, so the command can guard
scripted workflows.

### Judging the background estimate

Which of the three `bg_method` strategies suits a sample is not obvious in
advance, so `afm_nanofiber_analyzer/bg_quality.py` scores the result. The metrics exist to screen
which scans are worth training an ML model on: the classical pipeline's output
is what the ML tasks are trained against, so a scan whose background correction
went wrong supplies bad labels. `bgquality` reports them for bundles you
already have:

```powershell
python cli.py bgquality results\*.b2z --csv comparison.csv
```

Each bundle prints three lines, which are the seven metrics in condensed form:

```text
[1/5] CNF0425_US0_20250428-162857_T.ssp .b2z (trendfill)
    halo = -0.037 nm (asym -0.075, at 12.000 px, wide +0.005)
    stripes = 0.002 / 0.004 nm (row/col)
    mask footprint = +0.124 nm
```

| Printed as | Metric |
|---|---|
| `halo` | `halo_nm` |
| `asym` | `halo_asymmetry_nm` |
| `at ... px` | `halo_position_px` |
| `wide` | `halo_wide_nm` |
| `stripes` | `row_residual_nm` / `col_residual_nm` |
| `mask footprint` | `mask_footprint_nm` |

`at n/a px` means no significant extremum was found, which is also why `halo`
reads exactly `+0.000`: the search ran and there was no halo. The
`mask footprint` line is omitted for `tophat`, which builds no fiber mask.
`--csv` writes the same seven metrics unrounded, one row per bundle, under
their full names.

Plain `bgquality` scores each bundle against its own fiber mask, which is right
for looking at one run. Use `--union-mask`, or `bgcompare` below, when the
inputs are different settings applied to the same scan — otherwise the stripe
residuals are computed over different substrate masks and are not comparable.

The metrics are computed from the bundle every time and are deliberately not
stored in it. They are exactly reproducible from the arrays and parameters the
bundle already holds, so a stored copy would only save about a second per file
while making it possible to read back values from an older definition of the
metrics and compare them, unmarked, against current ones.

Three defects are measured. Each was observed to occur while the other two read
clean, and each points at a different fix.

**A halo beside fibers**, from a background estimate that is wrong close to
them. Read `halo_nm` against `global_threshold` (0.3 nm by default): a residual
above that binarizes as a phantom fiber running parallel to a real one.

| Metric | Meaning |
|---|---|
| `halo_nm` | Height left behind (positive) or over-subtracted (negative). Exactly `0.0` when the search found nothing. |
| `halo_asymmetry_nm` | A trough on one flank and a ridge on the other. This antisymmetric artifact averages to zero in any statistic that pools both flanks, so it needs its own number. |
| `halo_position_px` | How far from the fiber the defect peaks. A halo hugging the fiber points at the mask boundary, one further out at the smoothing window. |
| `halo_wide_nm` | A halo broader than the cross-section, which drags the cross-section's own reference level with it and would otherwise read as no halo at all. |

**Stripe residual**, from line-to-line offsets the background model did not
remove. `row_residual_nm` and `col_residual_nm` are the strength of horizontal
and vertical stripes; read them against `global_threshold` too, and read them
as a pair — a large ratio between them identifies the stripe direction and so
which `spline1d_axis` would fix it.

**A mask footprint**, from over-dilating the calibrator's fiber mask until it
excludes real substrate structure from the background pool. The model then
cannot reproduce that structure, and the fiber floats above the background.
`mask_footprint_nm` is the step this leaves at the dilation radius; it is unset
for `tophat`, which builds no fiber mask.

Halo detection samples a cross-section perpendicular to the local fiber
direction at points along the skeleton and never consults the binarized mask,
because a halo running parallel to a fiber merges into that fiber's binarized
component and becomes invisible to any mask-anchored measurement.

The halo is measured at the extremum located from the cross-section's
derivative — the fiber apex, then the turning point where the surface stops
descending — rather than by averaging a band placed by a rule of thumb, which
only partly overlaps the real feature and understates exactly the large halos
that matter most. Its distance from the fiber is reported alongside its height.

One limitation is worth knowing: a *positive* halo close enough to the fiber
only makes the flank decay more slowly, leaving the profile monotone with no
feature separating halo from fiber tail. `halo_nm` reads exactly `0.0` there,
which is the honest answer — but `mask_footprint_nm` and `halo_wide_nm` cover
the systematic versions of that case, so check those too. A trench at the same
distance always turns the profile around and is found.

How far each cross-section reaches is not a fixed number of pixels: the fiber
width is measured from the cross-section itself (at half maximum, so a halo
cannot influence it), and the sampled length grows with that width and with
the mask dilation radius. When the image is too small to reach that far, the
result says so in `warnings` rather than reporting features it never sampled.

There is deliberately no single composite score: combining these into one
number requires weights with no physical basis. Read them individually, and
compare methods on the same image rather than reading one value as an absolute
error budget. Add `--union-mask` to score every input over one identical pixel
set when the inputs are runs of the same file that differ only in `bg_method`.

### Comparing two processing conditions

Deciding between two settings means running both on the same inputs and
comparing. `bgcompare` pairs the bundles by filename, scores both over one
identical pixel set, and writes an image panel per file:

```powershell
python cli.py bgcompare results_trendfill results_spline1d --output-dir compare --csv compare.csv
```

Two things are always reported, and neither is optional, because omitting
either is how a wrong conclusion gets stated with confidence:

- **The fiber population is split** into real fibers (`--min-fiber-um`, 1 µm by
  default) and shorter fragments. A worse setting usually *adds* short,
  sub-nanometre false detections rather than degrading the real fibers, so a
  median pooled over everything collapses while every real fiber is untouched.
  On one bundled scan, `mask_dilation` 3 → 12 looks like a −85% height collapse
  pooled, and is −1.4% on fibers ≥1 µm with 160 spurious fragments added.
- **The calibrated, binarized and skeletonized images are rendered** side by
  side at a fixed display range. A fiber count of 2 versus 8 reads as "the
  fibers were lost" until the images show both fibers intact.

### Command-line fiber measurement

The per-fiber measurements shown by GUI04 are available through `measure`, and
the skeleton-pixel heights used by GUI03 are available through `heights`.
Both commands use `afm_nanofiber_analyzer.measure`, the same analysis layer as the GUIs. A
complete, unfiltered GUI04 export uses the same CSV writer as `measure` and is
byte-identical for the same bundle and scale; an active GUI04 height filter
intentionally exports only the filtered fiber portions.

```powershell
# Per-fiber statistics (length, height median/max, endpoints, kinks).
# --scale-um is optional: when omitted, the scan size recorded in each bundle
# is used. Pass it explicitly for older bundles that have no recorded scan size.
# The pixel size is resolved per axis, so add --scale-y-um for rectangular scans.
python cli.py measure results\*.b2z
python cli.py measure results\*.b2z --scale-um 2.0
python cli.py measure results --scale-um 2.0 --output-dir stats
python cli.py measure results\*.b2z --scale-um 5.0 --scale-y-um 2.5

# Skeleton-pixel heights (the data behind the GUI03 height histogram).
python cli.py heights results --output heights.csv

# Height profile of every fiber (the data behind GUI04's profile plot).
# --curated applies the exclusions and connections saved in GUI04.
python cli.py profiles results --curated --output profiles.csv
```

`measure` writes one `<stem>_fibers.csv` per bundle with columns `index`,
`length_nm`, `height_median_nm`, `height_max_nm`, `ep_count`, `kink_count`,
`kink_angles_deg` (semicolon-separated degrees), `straightness`,
`height_p90_nm`, `apparent_width_nm`, `width_measured` (1 when the width was
read from the fiber, 0 when the fallback was used), `line_reliable_fraction`,
`unjudged_count`, `touches_frame`, `cut_end_count`, `frame_weight`,
`unjudged_bridge_count` (bends not judged because their window reaches a
connection bridge), and `bridge_excluded_nm` (the length the bridges took out of the kink
density's divisor). `measure` applies no connection, so it writes these two as 0;
they are filled for connected fibrils in GUI04's export. Every row ends with the
scan sizes the lengths were measured at, `scale_x_um` and `scale_y_um` (µm), and
`scale_source`: `recorded` when they are the scan size the bundle records,
`entered` when `--scale-um` gave another one, or when the bundle records none and
the size was entered (`--scale-um`, or GUI04's prompt). Earlier column sets are
read back. `heights` prints a
per-bundle summary and optionally writes a long-format CSV (`bundle`,
`height_nm`) for regrouping and re-binning in external tools. `profiles`
writes one long-format CSV with one row per point along each fiber: `bundle`,
`fiber_index`, `point_index`, `length_nm` (distance along the fiber's
centerline from its first point), `height_nm`, `used_in_stats` (0 where GUI04's
profile plot draws the line dashed, the samples its height statistics leave
out), `kink` (1 at a kink), and the three scale columns of `measure`. GUI04
writes the same file for the fibers selected in its table, for every fiber in
the table, or from the detail window for the fiber shown. Without `--curated`
every skeleton fragment is one fiber; with it the fibers and their
`fiber_index` are those of GUI04's fiber table without a height filter, and a
bundle whose saved connection was made before it was re-analyzed is reported
as failed. Folder arguments expand to all bundles directly inside the folder.

### Running tests

The test suite uses pytest and runs in parallel through pytest-xdist
(`pyproject.toml` sets `-n auto`), so both packages are required — the
editable `[dev]` install above provides them. Unit tests run on small
synthetic inputs; the integration and strict-regression tests process bundled
real scans and compare their outputs against recorded baseline values.

```powershell
python -m pip install pytest pytest-xdist
python -m pytest tests/
python -m pytest tests/ -m "not slow"   # skip the real-scan integration test
```

The GUI tests build each plugin's window and drive GUI01 through a full batch
run, so they need a display. On Windows and on any desktop session they run as
part of the suite above; on a headless machine they skip themselves. CI runs
them on Linux under a virtual framebuffer:

```bash
xvfb-run -a python -m pytest tests/
```

### How the analysis works

[`docs/algorithms.md`](docs/algorithms.md) explains what the four preprocessing
stages — background calibration, binarization, skeletonization, and kink
detection — actually do, what each parameter changes, and why each decision was
made, with references into the source. Read it when you need to justify a
number this software reports rather than only reproduce it.
[`docs/algorithms.ja.md`](docs/algorithms.ja.md) is the Japanese counterpart.

[`docs/validation.md`](docs/validation.md) collects what the stages did on the
bundled scans and on synthetic data, and which of those results several
defaults were chosen by. Every number there describes the data it was measured
on, not the algorithm. [`docs/validation.ja.md`](docs/validation.ja.md) is the
Japanese counterpart.

The document is kept in step with the code mechanically:
`tests/test_algorithm_docs.py` verifies that every symbol it names still
exists, that every analysis parameter is documented, and fingerprints the four
algorithm modules so a change to what they compute fails the test suite until
the explanation has been reviewed.

[`docs/history.md`](docs/history.md) follows the same stages and the fiber
centerline from version 1.0.0 to commit `c43409b`, and shows on the bundled
scans what each change did; kink detection is scored against the kinks two of
the authors marked by hand. Read it when results differ between versions of
this software. Its figures, and the measurements behind its statements, come
from `scripts/make_history_figures.py`.
[`docs/history.ja.md`](docs/history.ja.md) is the Japanese counterpart.

[`docs/gui03_statistics.md`](docs/gui03_statistics.md) explains the statistics
GUI03 reports — what one sample is at each aggregation unit, the summary
statistics, the frame corrections of contour length, and the between-group
tests — with the code that computes them and references to the published
methods they follow. `scripts/check_gui03_docs.py` checks its code excerpts
against the code. [`docs/gui03_statistics.ja.md`](docs/gui03_statistics.ja.md)
is the Japanese counterpart.

### API documentation

The modules in `afm_nanofiber_analyzer/` are documented with Sphinx, which renders their
docstrings into an API reference, alongside the algorithm document above. The
published version is built from `main` by `.github/workflows/docs.yml` and
served from GitHub Pages.

To build it locally, install the `docs` extra and run Sphinx **from the `docs/`
directory** — the working directory matters, because `docs/docutils.conf` is
what allows inline markup to sit next to Japanese text in the bilingual
docstrings:

```powershell
python -m pip install -e ".[docs]"
cd docs
python -m sphinx -b html . _build/html
```

The entry point is then `docs/_build/html/index.html`.

## Data Format

The current analysis output is a single `.b2z` bundle per input file. Bundles
are written by `afm_nanofiber_analyzer/blosc2_io.py` using `blosc2.TreeStore`. The layout is
documented below so the bundles can be read without this project's code, and
`cli.py export` converts them to standard formats (see the end of this
section).

GUI01 writes these array keys:

| Key | Shape | Content |
|---|---|---|
| `calibrated` | `(H, W)` | Background-corrected AFM height image, floating point, in nm. |
| `binarized` | `(H, W)` | Binary nanofiber mask (nonzero = fiber). |
| `skeletonized` | `(H, W)` | Skeletonized fiber image (nonzero = centerline). |
| `bp` | `(H, W)` | Branch-point mask on the skeleton (nonzero = branch point). |
| `ep` | `(H, W)` | Endpoint mask on the skeleton (nonzero = endpoint). |
| `kp` | `(2, N)` | Kink-point pixel coordinates; see the convention below. |
| `dp` | `(2, M)` | Polyline vertices the kink rule of format 1.0 judged kinks at; written empty (`M` = 0) from format 1.1, whose rule does not decompose the line. |
| `ka` | `(N,)` | Kink interior angles in radians, one per `kp` column: the angle between the two arms read beside the bend, beyond the half width the probe rounds the apex over (see `docs/algorithms.md`, §4.3). |
| `ke` | `(N,)` | Excess turning each kink was judged by, in radians, one per `kp` column: the turning within ±0.75 W beyond what the fiber's own curvature on the flanks accounts for. Written from format 1.1. |
| `up` | `(2, K)` | Bends the kink rule measured within 1.5 apparent fiber widths of a fiber end, where it does not judge them; see the convention below. GUI04 draws them as grey hollow circles and never counts them. Written from format 1.1. |
| `original` | `(H+1, W+1)` | Raw height image in nm; present only when saving the original was requested. |

All image-like arrays in one bundle share the same `(H, W)` shape. The
background calibrator trims one pixel per axis, so `H` and `W` are one less
than the raw input size (and one less than `original` when present).

Coordinate convention: `kp[0]`, `dp[0]` and `up[0]` hold x (column) indices,
and `kp[1]`, `dp[1]` and `up[1]` hold y (row) indices — 0-based pixel positions in the
`calibrated` image. For example, `calibrated[kp[1][i], kp[0][i]]` is the
height at the i-th kink.

Each bundle also stores root metadata (blosc2 `vlmeta`):

| Key | Content |
|---|---|
| `params` | Analysis-parameter dictionary, identical to `<input_stem>_param.json`. Read back for `kinkangle_deg` (see below), and for `kink_decompose_px` on a bundle of format 1.0; the remaining fields are provenance. |
| `version` | Bundle format version (currently `"1.8"`, which does not store the bends below the kink threshold; the `wp`, `wa`, `we` and `weak_bend_floor_deg` of a `"1.6"` or `"1.7"` bundle are ignored. From `"1.7"` the cross-sections are sampled symmetrically about the track point and climbed to the fiber's crest without preferring one side of the section, so the centerline, and every curvature and kink read from it, do not depend on the direction the fiber was traced in; a `"1.6"` or older bundle was placed with the climb that prefers one side and is read that way. From `"1.6"` the kink rule searches for candidate bends down to a fixed excess turning of 10° instead of at the threshold. From `"1.5"` the apparent width W is read over a cross-section range that grows with the fiber, so a fiber spread over many pixels is not measured narrow; a `"1.4"` bundle was judged with the fixed ±12 px range and is read that way. From `"1.4"` W is read at the level halfway between each cross-section's base and the first maximum uphill from the track point, the fiber's own crest, so a taller neighbouring fiber does not set the level it is read at as long as the fiber has a maximum of its own; a `"1.1"` to `"1.3"` bundle was judged halfway to the cross-section's overall maximum and is read that way. From `"1.3"` the centerline and kinks are computed in the scan's physical geometry, so the angles on a scan with different X and Y pixel sizes are the specimen's; a `"1.2"` bundle was computed in pixel geometry and is read in it, a `"1.1"` bundle is measured along the half-maximum centerline, and a `"1.0"` bundle along its skeleton track until it is re-analyzed). |
| `centerline` | The centerline the kinks were judged on and the fibers are measured along, one of the `centerline_method` values. Required from format 1.2; a reader builds the fibers on exactly this line and refuses a 1.2 or later bundle that does not name a known one. |
| `software_version` | Application release that wrote the bundle. |
| `input_file` | Base name of the processed input file. |
| `input_sha256` | SHA-256 digest of the input file contents. |
| `created_utc` | Processing time as an ISO 8601 UTC timestamp. |
| `input_format` | Input interpretation. Text inputs record `kind`, `skiprows`, `n_cols`, and `encoding`; native `.gwy` inputs record `kind="gwy"` plus the selected channel id, title, and value-axis unit. |
| `spatial_calibration` | Physical scan size: `scan_size_x_um`, `scan_size_y_um`, and `source` (`input_header`, `manifest`, or `manual`). Present only when the scan size is known. |
| `apparent_width` | The apparent width W the kink rule scaled its lengths by: `median_px` over the traced components, `component_count`, and `fallback_count` with `fallback_px`, the fixed width substituted where a component's sections gave none. This is the physical scale the bundle's kinks were judged at. |
| `pixel_lengths_nm` | Present only in bundles written by 2.0.x when the scan size was known: what each pixel-unit setting amounted to in nanometres on that scan. Not written by this release and ignored by readers; the same values follow from `params` and `spatial_calibration`. |

The provenance keys (`software_version`, `input_file`, `input_sha256`,
`created_utc`, `input_format`, `spatial_calibration`, `apparent_width`,
`pixel_lengths_nm`) are optional: bundles
written by older releases lack them, and readers must not require them. When
`spatial_calibration` is present, `measure` and GUI04 default the scale to its
recorded value, so fiber lengths are reproducible from the bundle alone.

The kink thresholds in `params` are read back rather than treated as pure
provenance. GUI04 recomputes kink points whenever it builds a track the bundle
does not contain — a fibril reconnected from fragments, or a sub-fiber cut out
by the height filter — and those fibers are then displayed and measured beside
fibers whose kinks came straight from the bundle. Taking `kinkangle_deg` from
the bundle keeps one rule in one image. `kink_decompose_px` no longer affects an
analysis; a bundle of format 1.0 still applies the value it recorded when GUI04
rebuilds a fibril in it, because that bundle was judged by the earlier polyline
rule (see `docs/algorithms.md`, §4.6). A bundle written before a threshold was
recorded simply lacks it, and the analysis then falls back to the value that
run used.

GUI01 also writes `<input_stem>_param.json` for analysis parameters. The raw
AFM image is not duplicated in the bundle by default because it can be
reloaded from the source input file.

### Bundles edited by hand

A bundle saved by the Bundle Editor (GUI06) has the array keys above and the
same format version, and three additions that a bundle written by the analysis
does not have:

| Where | Key | Content |
|---|---|---|
| metadata | `manual_edit` | A list with one record per save, oldest first. A record names the results that hold changes made by hand (`edited_layers`), the results that had not been computed again after something they are computed from changed (`stale_layers`), and the stages run again in that session (`rerun_stages`). Results are named `fiber_mask`, `calibrated`, `binarized`, `skeletonized` and `kinks`; stages are named `mask`, `bg`, `binarize`, `skeletonize` and `kink`. It also records the bundle the edit started from (`source_bundle`, `source_sha256`), the time (`edited_utc`), the release (`software_version`) and, when a name was entered, the `editor`. |
| metadata | `kink_arms` | The kinks whose angle a person set, each as `[kink_x, kink_y, first_x, first_y, second_x, second_y]`: the pixel of the kink and the two skeleton pixels chosen as the ends of its arms. For these kinks `ka` is the angle between the two arms and `ke` is π minus it; every other kink keeps what the kink rule stored. |
| array | `fiber_mask` | `(H, W)`, nonzero = masked. The ridge mask of the background calibration, stored when it is known to belong to the bundle: it was edited, detected or used in the session, the opened bundle stored it, or the repeated calibration reproduced the stored heights with it. Only GUI06 reads it. |

The presence of `manual_edit` states that the bundle can no longer be
reproduced from its input file and `params` alone. These keys do not raise the
format version, because no array of a GUI01 bundle changes its key, shape or
unit. `cli.py validate` accepts an edited bundle, and `cli.py export` writes
the additions with the rest.

### Exporting bundles to standard formats

`.b2z` is a project-specific container. To use analysis results outside this
project, export bundles to standard formats:

```powershell
python cli.py export results\*.b2z                # one .npz archive per bundle
python cli.py export results\*.b2z --format csv   # one CSV file per array key
```

Both formats are accompanied by a `<stem>_meta.json` sidecar holding the
bundle metadata. NumPy `.npz` archives can be read with standard tooling from
Python, MATLAB, R, and Julia.

## Architecture

The application separates GUI plugins from the reusable modules they call:

- `Main.py` launches GUI plugins discovered in `guis/`.
- `guis/` contains the user-facing tkinter tools.
- `afm_nanofiber_analyzer/` contains AFM I/O, background calibration, segmentation,
  skeleton cleanup, kink detection, fiber containers, bundle I/O, translation,
  and shared UI helpers.

GUI01 writes one compressed `.b2z` bundle per analyzed input file. Downstream
GUIs read those bundles directly. GUI06 saves a bundle corrected by hand under
another name and never overwrites the one GUI01 wrote.

## Selected Directory Structure

```text
AFM_Nanofiber_Analyzer/
|-- Main.py
|-- cli.py
|-- babel.cfg
|-- build.py
|-- check.py
|-- prepare_translate_catalogs.py
|-- pyproject.toml
|-- requirements.txt
|-- requirements.lock.txt
|-- requirements-ml.txt
|-- run_venv.bat
|-- run_conda.bat
|-- run_venv.sh
|-- run_conda.sh
|-- guis/
|   |-- GUI00_Format_Converter.py
|   |-- GUI01_Image_Preprocessor.py
|   |-- GUI02_PlotProfiler.py
|   |-- GUI03_Fiber_Morphology_Statistics.py
|   |-- GUI04_Tracking_fiber.py
|   |-- GUI05_Thumbnail_Viewer.py
|   |-- GUI06_Bundle_Editor.py
|   |-- GUI07_ML_Model_Trainer.py
|   |-- GUI08_ML_Model_Compare.py
|   |-- GUI09_ML_Connect_Annotator.py
|   |-- GUI10_ML_Mask_Annotator.py
|   `-- __init__.py
|-- afm_nanofiber_analyzer/
|   |-- afm_io.py
|   |-- bg_calibrator.py
|   |-- bg_calibrator_shimadzu.py
|   |-- bg_mask_filter.py
|   |-- blosc2_io.py
|   |-- bundle_edit.py
|   |-- bundle_schema.py
|   |-- fiber.py
|   |-- fiber_tracking_image.py
|   |-- gwy_convert.py
|   |-- gwy_io.py
|   |-- imp_tools.py
|   |-- kink_detector.py
|   |-- measure.py
|   |-- ml_connect_dataset.py
|   |-- ml_connect_features.py
|   |-- ml_connect_labels.py
|   |-- ml_dataset.py
|   |-- ml_features.py
|   |-- ml_mask_labels.py
|   |-- ml_model.py
|   |-- ml_schema.py
|   |-- ml_train.py
|   |-- pipeline.py
|   |-- plugin_launch.py
|   |-- processed_image.py
|   |-- segmenter.py
|   |-- skeletonizer.py
|   |-- translator.py
|   |-- ui_tools.py
|   `-- __init__.py
|-- tests/
|-- locale/
|   |-- English/
|   |   `-- LC_MESSAGES/
|   |-- Japanese/
|   |   `-- LC_MESSAGES/
|   `-- Chinese/
|       `-- LC_MESSAGES/
|-- assets/
|   `-- afm_symbol.png
|-- figures/
|   |-- gui01.png
|   |-- gui02.png
|   |-- gui03.png
|   |-- gui04.png
|   |-- guis.png
|   `-- pipeline.png
|-- README.md
`-- README.ja.md
```

Windows `.bat` helper scripts are intentionally kept ASCII-only. Japanese
comments in UTF-8 batch files can be misread by `cmd.exe` under the system code
page and executed as garbled commands, so Japanese maintenance notes belong in
Markdown documentation such as this README's Japanese counterpart, `README.ja.md`.

## Core Modules

| Module | Main contents |
|---|---|
| `afm_nanofiber_analyzer/afm_io.py` | Text/CSV AFM loader with automatic header, column, and encoding detection, explicit format override, and layout-consistency verification. |
| `afm_nanofiber_analyzer/bg_calibrator.py` | `BGCalibrator`, with `trendfill`, `tophat`, and `spline1d` background methods (`inpaint` is the retired name for `trendfill` and is still accepted in saved parameter files; `spline2d` was removed after 1.0.0). `BGCalibrator.calibrate_with_mask` repeats the calibration with a given fiber mask in place of the detected one, for GUI06. |
| `afm_nanofiber_analyzer/bg_calibrator_shimadzu.py` | Compatibility shim keeping the historical `BG_Calibrator_shimadzu` name importable. |
| `afm_nanofiber_analyzer/bg_mask_filter.py` | Apply the background stage's fiber-mask cleanup (small-component removal, then dilation) to an externally produced mask, so a background-mask model's prediction can be compared with the classical mask at the stage the pipeline actually uses. |
| `afm_nanofiber_analyzer/blosc2_io.py` | Blosc2 array storage and `.b2z` TreeStore bundle helpers. |
| `afm_nanofiber_analyzer/bundle_edit.py` | GUI-independent state of the Bundle Editor (GUI06): finding the original data of a bundle and recomputing its ridge mask (`load_edit_session`), hand edits of the masks and kinks with undo and re-running single analysis stages on the edited results (`BundleEditor`, `KinkEditor`), and saving an edited bundle with its `manual_edit` record (`save_edited_bundle`). |
| `afm_nanofiber_analyzer/bundle_schema.py` | Executable `.b2z` contract: required keys, array shapes, value ranges, units, coordinate convention, and format version, with `validate_bundle` enforcing them at write and load time. |
| `afm_nanofiber_analyzer/connect_selection.py` | Fiber-connection results stored in `<stem>_connect.json` beside the bundle: written by GUI04, applied by `afm_nanofiber_analyzer/measure.py`. What is stored is which fragments are joined, in what order and orientation — named by anchor pixels, with a fingerprint of the skeleton they were found on, so a re-analyzed bundle is refused rather than measured against a plan describing a skeleton it no longer has. Whether a join was automatic or manual is deliberately not recorded. |
| `afm_nanofiber_analyzer/fiber.py` | Immutable `Fiber` dataclass for fiber geometry, height profile, kink indices, and endpoint indices. |
| `afm_nanofiber_analyzer/fiber_connector.py` | Reconnection of skeleton fragments split at crossings/branches into whole fibrils, split into a search (`plan_from_auto_connect`) and a construction (`build_connected_fibers`) so the decision the search reaches can be stored and rebuilt without searching again. `connection_candidates` backs GUI04's manual connection. |
| `afm_nanofiber_analyzer/group_compare.py` | Between-group comparison for GUI03: Mann-Whitney U with Holm correction over all pairs and two-sample KS, plus Cliff's delta as an effect size that does not grow with sample size. |
| `afm_nanofiber_analyzer/fiber_selection.py` | Manual fiber exclusions stored in `<stem>_excluded.json` beside the bundle: written by GUI04, applied by `afm_nanofiber_analyzer/measure.py`. An exclusion is an anchor pixel on the excluded fiber's track rather than a list index, so it keeps its meaning when fiber connection renumbers the list. |
| `afm_nanofiber_analyzer/fiber_tracking_image.py` | `FiberTrackingImage`, used by GUI04 to rebuild and track fibers from GUI01 bundle outputs. |
| `afm_nanofiber_analyzer/gwy_convert.py` | Conversion of files this software cannot read into `.gwy` through Gwyddion's `gwyconvert` (optional `convert` dependency), shared by GUI00 and `cli.py convert`: extension-based selection, `<original file name>_converted.gwy` output, skipping of existing outputs, and rejection of results without a length-unit channel. |
| `afm_nanofiber_analyzer/gwy_io.py` | Lazy-loading reader for native, multi-channel Gwyddion `.gwy` files, including channel selection, length-channel conversion to nm, and scan-size extraction. |
| `afm_nanofiber_analyzer/imp_tools.py` | Skeleton morphology helpers, endpoint/branch-point detection, line tracing, and path-distance conversion. |
| `afm_nanofiber_analyzer/kink_detector.py` | `KinkDetector`, which detects kink points from tracked skeleton components. |
| `afm_nanofiber_analyzer/measure.py` | GUI-independent fiber measurement on `.b2z` bundles: `measure_bundle`, per-fiber `FiberStats`, `collect_fiber_stats` (per-fiber statistics over many bundles), `isolated_fiber_flags` (which fibers touch no other fiber), skeleton-height collection, and the CSV writers shared by GUI03/GUI04 and `cli.py`. |
| `afm_nanofiber_analyzer/ml_connect_dataset.py` | Build fragment-pair training datasets from bundles and their label sidecars, with per-image grouping. Only decided candidates become samples. |
| `afm_nanofiber_analyzer/ml_connect_features.py` | Order-independent feature extraction for a candidate fragment-end pair, including height sampled along the gap -- the evidence the classical distance-and-angle rule never uses. |
| `afm_nanofiber_analyzer/ml_connect_labels.py` | Executable contract for the connection-label sidecar: verdict vocabulary, skeleton binding by hash, and validation. Depends only on the standard library and NumPy. |
| `afm_nanofiber_analyzer/ml_dataset.py` | Build per-pixel training datasets from `.b2z` bundles for each ML task (binarization, background mask, background surface), with per-image grouping, class balancing, and the one-pixel raw/processed alignment. Depends only on NumPy and the pipeline (no scikit-learn). |
| `afm_nanofiber_analyzer/ml_features.py` | Per-pixel multi-scale feature extraction (smoothed height, gradient, Laplacian, Hessian eigenvalues) with per-image robust normalization, shared by the ML preprocessing stages. |
| `afm_nanofiber_analyzer/ml_mask_labels.py` | Executable contract for the mask-correction sidecar: the three-valued edit layer, binding to the corrected image by hash and to the base mask by name, and validation. Stores the difference from the pipeline's mask rather than a finished mask, so a human-judged pixel stays distinguishable from an unexamined one. Depends only on NumPy and `afm_nanofiber_analyzer/blosc2_io.py`. |
| `afm_nanofiber_analyzer/ml_model.py` | Save, load, and run model files (one extension per task): export a trained classifier to ONNX, pack it with its manifest, and run ONNX inference. Verifies the manifest, ONNX SHA-256, and feature spec on load; imports the ML runtime lazily. |
| `afm_nanofiber_analyzer/ml_schema.py` | Executable model-file contract: archive layout, manifest keys, task/framework vocabularies, the per-task file extensions, and `validate_manifest`. Depends only on the standard library. |
| `afm_nanofiber_analyzer/ml_train.py` | Train and group-aware cross-validate the decision-tree models (`RandomForest` / `HistGradientBoosting`), as a classifier or, for the background surface, a regressor; scikit-learn is a training-only dependency. |
| `afm_nanofiber_analyzer/pipeline.py` | `ProcParams` parameter schema, stage construction, and `process_file`, the GUI-independent pipeline driver shared by GUI01 and `cli.py`; the `.b2z` contract itself lives in `afm_nanofiber_analyzer/bundle_schema.py`. |
| `afm_nanofiber_analyzer/plugin_launch.py` | Starts a GUI plugin in its own process through `Main.py --run-plugin`, optionally handing it files, many of them through a list file; used by the launcher, by GUI01's buttons that open its results in GUI02, GUI03 and GUI04, and by GUI05's buttons that open the selected bundles in GUI02, GUI03 and GUI04. |
| `afm_nanofiber_analyzer/processed_image.py` | `ProcessedImage`, the container passed through the GUI01 preprocessing pipeline. |
| `afm_nanofiber_analyzer/segmenter.py` | `Segmenter`, which builds binary nanofiber masks from calibrated AFM images. |
| `afm_nanofiber_analyzer/skeletonizer.py` | `Skeletonizer`, which thins segmented masks, prunes branches, and labels skeleton components. |
| `afm_nanofiber_analyzer/translator.py` | gettext language selection helpers. |
| `afm_nanofiber_analyzer/ui_tools.py` | Shared tkinter, matplotlib, logging, dialog, and export helpers used by the GUI plugins. |

## Adding a GUI Plugin

1. Add a Python file under `guis/`.
2. Define a literal `PLUGIN_INFO` dictionary near the top of the file.
3. Define a typed `main() -> None` entry point.

Example:

```python
PLUGIN_INFO = {
    "name": "My Tool",
    "description": "Short launcher-facing description.",
}


class App(tk.Tk):
    ...


def main() -> None:
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
```

`Main.py` discovers plugin files automatically. `PLUGIN_INFO` values must remain
plain literals because the launcher reads them with `ast.literal_eval()`.
Plugin names are shown as fixed English strings. Plugin descriptions are also
plain literals in the plugin file, but `Main.py` passes them through gettext
after AST parsing so they can be translated through the locale catalogs.
Do not insert `\n` in `PLUGIN_INFO["description"]` only to tune launcher line
wrapping. Keep the description as natural text; the launcher UI is responsible
for wrapping it. Splitting the Python string literal across source lines is fine
as long as it does not add an actual newline to the value.
When changing `PLUGIN_INFO["description"]`, refresh the translation catalogs so
the corresponding `msgid` is available to translators.

`PLUGIN_INFO` may also define an optional numeric `order` key. The launcher
sorts buttons by this value (smaller first); plugins without `order` appear
after the ordered ones, in filename order. Unknown `PLUGIN_INFO` keys are
ignored for forward compatibility. The plugin contract — a literal
`PLUGIN_INFO` with non-empty `name` and `description` strings, a top-level
`main()`, an `if __name__ == "__main__":` guard, and no GUI launch at import
time — is enforced by `tests/test_plugins.py`, so a violating plugin fails the
test suite instead of degrading silently in the launcher.

## Development Utilities

- `check.py` scans Python imports and writes `requirements.txt`; `--verify`
  reports drift between code imports, `pyproject.toml`, and the installed
  environment, and `--pin` regenerates `requirements.lock.txt` after the
  consistency checks and the test suite pass.

  ```powershell
  python check.py            # regenerate the loose requirements.txt
  python check.py --verify   # CI-style check: code imports vs pyproject vs environment
  python check.py --pin      # re-lock requirements.lock.txt after all checks and tests pass
  ```

  `--verify` exits nonzero when an import is missing from `pyproject.toml`
  dependencies (or vice versa), when a scanned dependency is not installed, or
  when `pip check` reports version conflicts. `--pin` runs those same checks
  plus the pytest suite, and rewrites `requirements.lock.txt` only when
  everything passes, so the lock file always records a version set that the
  tests have actually validated.
- `build.py` verifies imports, collects PyInstaller materials, writes
  `Main.auto.spec`, runs PyInstaller, and copies project resource folders.
- `prepare_translate_catalogs.py` refreshes gettext catalogs, extracts plugin
  descriptions, and removes obsolete translation entries.

## Known Limitations

- Text/CSV values without a declared value unit are assumed to be
  nanometers. A declared length unit (Shimadzu `[DATA Unit(...)]`, Gwyddion
  `# Value units`, a single-column label such as `Height(nm)`) is converted
  automatically, and a declared unit that is not a length is refused; other
  unitless exports must be converted before loading.
- Single-column (Bruker NanoScope) exports must contain a perfect-square number
  of height values, because the data is reshaped to a square `(s, s)` image.
- Length measurements require a physical scan size from the input metadata or
  the GUI/CLI. GUI01 requires one before processing; `cli.py measure` fails
  clearly if neither the bundle nor `--scale-um` supplies it. GUI02 and GUI04
  keep their current editable scale for older inputs that lack recorded
  calibration, so users must verify or replace that value.
- The background calibration and default parameters were developed and tuned on
  Shimadzu SPM-9600 scans. Other instruments are supported, but may need
  parameter adjustment for good segmentation and skeletonization.
- The background methods work in fixed pixel lengths, so on a scan whose
  fibers span many pixels they can subtract part of each fiber's height as
  background; when fibers span about three times their usual pixel width,
  the default settings may detect no fiber at all. GUI01 and `cli.py process`
  warn when an analysis lies outside the limits each method was checked to,
  when part of the fibers' relief is measured in the subtracted background, or
  when no fiber width could be measured (see the Image Preprocessor section
  above).
- Pixel noise biases two measurements of wide fibers. A fiber's height is the
  crest of each cross-section, the largest of the samples near its top, so it
  reads high by more the noisier the scan and the wider the fiber: on synthetic
  2 nm fibers about 0.03 nm at 0.05 nm noise and 0.18 nm at 0.2 nm noise, 24 px
  wide. On fibers 24 and 32 px wide, 0.15 nm of noise made the measured apparent
  width half or less, which also rescales the centerline placement and the kink
  rule. Scans whose noise is small against the fiber height are measured
  closely, and GUI01 and `cli.py process` warn when the typical fiber height is
  less than 20 times the pixel noise; see
  [Evaluation on particular data](docs/validation.md) §4.15–§4.17.
- The angle stored for a kink is read between two arms whose centres lie two
  apparent widths apart, and the fiber's own turning between them is not
  subtracted. On a fiber that curves around the kink, the angle therefore reads
  sharper where the fiber curves the same way as the kink and blunter where it
  curves the opposite way, by about two apparent widths divided by the radius
  (in radians): on synthetic corners placed on fibers curving at a radius of
  40 px, with an apparent width of 5.75 px, 17° sharper and 19° blunter.
  Whether a bend is a kink does not depend on it, because the kink rule
  subtracts the fiber's own curvature before it judges. On the bundled scans the
  median of this turning over all kinks was 0°, and the kinks where it was
  largest lay at crossings, on faint strands and tangles, and where a fiber runs
  into background texture, rather than on smoothly curving fibers; see
  [Evaluation on particular data](docs/validation.md) §4.5.
- At the default `low_threshold` (1.8 nm; GUI01's "Height threshold to remove
  low-height components") the analysis measures the main, thicker fibrils.
  Binarized components whose maximum height stays below it are removed, and on
  the bundled scans most of them were thin strands the authors judged to be
  fibrils peeled from the thicker ones. To measure such strands, lower
  `low_threshold`. Only strands that the earlier binarization steps keep as
  components are then added, and scan-line streaks and glitch pieces are added
  with them; exclude those in GUI04. A low strand joined to the end of a kept
  fiber becomes part of that fiber and can only be excluded with it. See
  [Evaluation on particular data](docs/validation.md) §2.7.
- Binarization removes components shorter than a fixed number of pixels, so
  the shortest fiber an analysis keeps is longer, in nanometers, on a coarser
  scan, and length distributions of scans at different pixel sizes start at
  different lengths. GUI03 warns when the bundles pooled in one group have
  different floors and leaves every fiber in. The floor is taken at each bundle's median apparent width, so a
  fiber narrower than the median can still be lost somewhat above it; see
  [Evaluation on particular data](docs/validation.md) §2.8.
- Kinks are counted at the threshold each bundle was analyzed with, so bundles
  analyzed at different `kinkangle_deg` values are not compared on the same
  rule; GUI03 warns when they differ, and they are compared on one rule only
  after being analyzed again at one threshold.
- The graphical tools require a working Tk installation and are primarily
  developed and tested on Windows; the CLI and library are platform-independent.
- The `.b2z` bundle is a project-specific container. Use `cli.py export` to read
  results in other environments (NumPy `.npz` or CSV).

## Getting Help and Support

- **Bug reports and feature requests:** open an issue on the
  [issue tracker](https://github.com/FibrousBiomaterials/AFM_Nanofiber_Analyzer/issues).
- **Questions and usage help:** see
  [CONTRIBUTING.md](CONTRIBUTING.md#getting-help-and-support) for where to ask.
- When sharing a problem, please avoid attaching unpublished research data to
  public issues; a description of the file format is usually enough to
  reproduce loading problems.

## Citation

If you use this software in your research, please cite it as:

```bibtex
@software{afm_nanofiber_analyzer,
  author    = {Kiyoto, Shingo and Ito, Tomoki and Mayumi, Keita and Kobayashi, Kayoko},
  title     = {AFM Nanofiber Analyzer},
  year      = {2026},
  version   = {2.0.1},
  url       = {https://github.com/FibrousBiomaterials/AFM_Nanofiber_Analyzer}
}
```

### Related publications

The precursor scripts that this toolkit packages and extends were used in the
following studies by the authors, which illustrate the AFM-based nanofiber
analyses it supports:

- Ito, T., Daicho, K., Fujisawa, S., Saito, T., & Kobayashi, K. (2022).
  Atomic-scale dents on cellulose nanofibers: the origin of diverse defects in
  sustainable fibrillar materials. *Nanoscale Horizons*, 7, 1186–1191.
  <https://doi.org/10.1039/D2NH00355D>
- Ito, T., Daicho, K., Fujisawa, S., Saito, T., & Kobayashi, K. (2025).
  Defectless and uniform single-crystallite dispersions of sustainable wood
  nanocellulose with a regulated right-handed twist periodicity.
  *Nano Letters*, 25, 6085–6091.
  <https://doi.org/10.1021/acs.nanolett.4c06483>
- Mayumi, K., Ito, T., Kiyoto, S., Wada, M., & Kobayashi, K. (2026).
  Cross-sectional dimensions of tunicate nanocelluloses: broad size
  distribution and their origins. *Cellulose*, 33, 3903–3914.
  <https://doi.org/10.1007/s10570-026-07059-3>

## Authors

| Name | Contributions |
|---|---|
| Shingo Kiyoto | Packaging, Release preparation, Documentation, Feature implementation, Validation |
| Tomoki Ito | Core implementation (lead) |
| Keita Mayumi | Feature implementation, Validation |
| Kayoko Kobayashi | Conceptualization, Software initial implementation |

The original core codebase was implemented by Tomoki Ito, and the current
software builds upon it.

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE) for
details.

The overview artwork in `assets/afm_symbol.png` was generated with ChatGPT
(OpenAI).

## Acknowledgements

The background calibration workflow includes methods developed for Shimadzu
SPM-9600 AFM data. Related AFM image-processing work is available at
<https://github.com/terio0819/Image-processing-of-AFM-image>.
