# Fiber Tracker (GUI04)

Fiber Tracker lists every fiber of a bundle with its measured values, shows
each fiber on the height image, and lets the fibers be curated — fragments
joined into whole fibrils and unwanted objects excluded — before Fiber
Morphology Statistics (GUI03) aggregates them. How each value is computed is
explained in [gui04_measurements.md](../gui04_measurements.md), and the
Details section below describes every rule.

![Fiber Tracker with a bundle open: the fiber list with the values of each
fiber, and the height image with every fiber numbered in its box; the selected
fiber is framed in yellow.](images/gui04.png)

## Opening a bundle

Press **Open File**, or **Open in GUI04** in Image Preprocessor (GUI01) or
Thumbnail Viewer (GUI05). One bundle is open at a time, and the window title
names it. **Scale (µm)** holds the scan size the bundle records; a size entered
there measures the lengths at that size instead, and the log says so.

## The fiber list and the overview

Each row of **Fiber List** is one fiber. Resting the pointer on a column
heading explains the value, and **About the Measurements** lists all of them.
A `≥` in front of a length marks a lower bound: the fiber continues past what
was measured, at the edge of the scan or at a cut.

Selecting a row frames the fiber in the **AFM Overview**. Shift+click selects a
range of rows and Ctrl+click adds rows one at a time.

- **Height** / **Color-coded fibers** chooses how the overview is drawn.
- **Auto**, **vmin** and **vmax** set the color range; the **Font Size**
  entries set the text sizes.
- The tools under the overview pan and zoom it. **Show Whole Image** returns to the whole
  image, **Zoom to Selection** zooms in until the selected fiber fills the
  view, and **Numbers & Boxes** shows or hides the fiber numbers and dashed
  boxes (the yellow frame of the selection stays).
- **Save Image** saves the overview as it is drawn, zoom included.
- **Individual View** opens the selected fiber in windows of its own: the
  enlarged image with its centerline and kinks, and its height profile, each
  with its own display settings and **Save Image**. The height profile window
  also has **Save as CSV**, which saves the data of the plot for that fiber.
- **Save as CSV** saves the values of the fibers in the list.
- **Profile CSV** saves the data of the height profile plots, for the
  **Selected fibers** or for **All fibers in the list**: one row per point
  along a fiber, with its length along the centerline (`length_nm`), its height
  (`height_nm`), 0 in `used_in_stats` where the plot draws the line dashed, and
  1 in `kink` at a kink. `fiber_index` is the fiber's number in the list.
  `python cli.py profiles --curated` writes the same file for many bundles at
  once, with the exclusions and connections saved in this window; its rows
  match the list when no height filter is applied. Without `--curated` every
  skeleton fragment is one fiber, numbered differently from the list.

**Height Filter** keeps, of each fiber, the stretches whose height lies
between **Minimum** and **Maximum** (nm). Checking or clearing it applies at
once.

## Joining fragments (Connection)

The skeleton is split at crossings and branches, so one fibril can be listed as
several fragments. They can be joined:

| Button | Action |
|---|---|
| **Auto Connect** | Searches for fragments whose position, direction and height continue each other, and joins them. The result is kept; it asks before replacing an existing connection. |
| **Auto Connect Settings** | The thresholds of the search, used at the next **Auto Connect**. |
| **Connect Manually** | For the selected fiber, lists the candidates near its ends, with whether the automatic search would accept each, and joins the one chosen. |
| **Disconnect** | Lists every junction, shows the chosen one in the overview, and cuts it or all of them. |
| **Undo** | Undoes the last connection operation (an automatic run, a manual join or a disconnection). |

## Excluding fibers (Exclusion)

| Button | Action |
|---|---|
| **Exclude selected** | Takes the selected fibers out of the list, the overview and the CSV. |
| **Exclude non-isolated** | Excludes every fiber whose whole length could not be measured: one that touches another fiber, reaches the edge of the scan, or has a continuation the connector finds. Disconnect all junctions first. In a dense sample few fibers, or none, may remain; that is the result, not a fault. |
| **Undo last** | Undoes the last exclusion; pressing it again walks further back. |
| **Select by Region** | Drag a rectangle on the overview to select every fiber it touches (Ctrl adds to the selection; Esc cancels). Check the frames, then press **Exclude selected**. |
| **Exclusion settings** | Lists the exclusions, and restores any one or all of them. |

## Saving the curation

**Save Curation** writes the exclusions and the connection together, to
`<bundle name>_excluded.json` and `<bundle name>_connect.json` beside the
bundle. Fiber Morphology Statistics reads both files (its **Apply exclusions**
and **Apply connection**), so it aggregates the fibers this window shows. The
button can be pressed only while there are unsaved changes, and leaving a bundle
with unsaved changes asks whether to save them.

A bundle analyzed again in the Image Preprocessor after its curation was saved
no longer has the skeleton that curation refers to. Opening it asks whether to
open it without the saved curation: **Yes** opens it with nothing connected or
excluded and leaves both files as they are, and **No** leaves the window as it
was. **Save Curation** is then enabled before anything is changed, and pressing
it replaces both files with what the window shows.

**Save Log** saves the log as a text file.

## Details

The fiber table lists length, median, maximum and 90th-percentile height,
`straightness`, `curvature`, endpoint and kink counts, `kink density`, the
number of bends measured but not judged (`unjudged`), the apparent width `W`
the kink rule was scaled by, and the fraction of the fiber's line that was
actually located on the fiber (`reliable`), for each fiber. Those values are
the same ones GUI03 histograms, computed by the same `afm_nanofiber_analyzer.measure` functions
and shown here beside the fiber they describe, because a pooled distribution
gives no way to tell whether an individual value is right. Select a row and
the overview highlights that fiber, so a number can be read against the shape
it came from. The table scrolls horizontally, which keeps every column
reachable without squeezing the overview. A `≥` in front of a length marks a
lower bound: the fiber reaches the frame, or has an end cut at a crossing or by
the height filter, so it continues past what was measured.

Heights are the crest of each height cross-section, not the image read at the
line, and the median, maximum and 90th percentile leave out the last width of
an end that is a cut at a crossing rather than a fiber end, and any bridge the
fiber connector interpolated; the height profile draws those samples dashed.
`kink density` divides by the judged length — the contour less 1.5 widths at
each end, where the kink rule judges nothing — so a fiber too short to judge
shows a blank cell rather than 0. A blank `W` cell means the fiber's sections
gave no usable width and the fixed fallback was used; the log says how many.

Kink angles have no column. A cell holds one number, but the kinks along a
fiber are distinct defect events rather than repeated measurements of a single
fiber property the way height pixels are, so a per-fiber summary of them
describes no property of the fiber — and for most fibers it would degenerate,
since a fiber usually carries zero or one kink. The individual angles are
exported in full by the CSV, in the `kink_angles_deg` column.

A curvature cell can be blank: a fiber shorter than the curvature window has no
curvature, and showing 0 would read as perfectly straight. A kink density of 0
is not blank, because zero kinks over a judged contour length is a real
measurement. The log reports how many fibers the curvature window excluded.
That window is the `afm_nanofiber_analyzer.measure` default, which is also GUI03's default.

Kinks are drawn as filled cyan points on the fiber's line, in the fiber view
and in the overview. A bend closer than 1.5 apparent widths to an end of a
fiber is drawn as a grey hollow circle instead: the kink rule measures it but
does not judge it, because too little fiber lies on one side, and it is not
counted in any kink number (see `docs/algorithms.md`, §4.4). The reference
kink detection was developed against was marked by an AI coding agent
(`docs/validation.md`, §4.4). Against the kinks two of the authors marked on the
same scans, independently and without having seen the detector's output, it
found 64 of the 76 both marked as clear (`docs/validation.md`, §4.19). Check
kink counts against the drawn points before relying on them.

Skeleton fragments split at crossings and branches can be reconnected into
whole fibrils before measurement. "Auto Connect" searches for continuations and
adopts what it finds; "Connect Manually" offers, for one selected fiber, the
candidates near its ends — with the distance, the angle, and whether the
automatic search's gates accept each one — so a continuation the automatic
gates declined can still be joined by eye; each partner fiber is listed once.
"Disconnect" lists every junction in the image and cuts the chosen ones, or
all of them. "Undo" walks back one connection operation (an automatic run,
a manual join, or a disconnection), so undoing a disconnection joins the
fibril again. These are buttons rather than a mode switch because what they
produce is a result that is kept: pressing "Auto Connect" again discards the
current connection (it asks first), and editing a threshold changes nothing
until the next press. Connection and the height filter compose in "connect,
then filter" order: with both in effect the height filter slices each
connected fibril by its own height profile (including bridge heights), so the
two are not mutually exclusive.

"Save Curation" writes the exclusion set and the connection result together,
to `<stem>_excluded.json` and `<stem>_connect.json` beside the bundle, so the
Fiber Morphology Statistics can aggregate the same population this window is
showing. One press writes both and there is no way to write only one: while
they had separate buttons, saving the connection, turning it off, curating as
fragments and saving the exclusions left the pair on disk describing a state
that was never on screen, and GUI03 then aggregated 29 whole fibrils where the
window showed 56 fragments with nothing to say so. What is stored is which
fragments are joined, in what order and orientation — not the settings that
produced them, and not whether a join was automatic or manual. Storing the
result is what stops an exclusion from *creating* a connection: with `A-B-C`
recorded and `B` excluded, `A` and `C` stay separate, where re-running the
search would have joined them because `C` had become `A`'s only remaining
candidate. Fragments are named by an anchor pixel on their track and the file
carries a fingerprint of the skeleton it was built on, so re-analyzing the
bundle in the Image Preprocessor makes the measurement refuse the file rather
than silently measure against a skeleton that no longer exists. Loading a
bundle that carries such a file restores its connection, and the save button is
enabled exactly when the file no longer matches what the window shows. Unlike
the exclusion sidecar, saving with nothing connected records an empty result
rather than deleting the file, which keeps the thresholds that were tuned.

Fibers can also be excluded by hand: select one, check it in the overview, and
"Exclude selected" drops it from the table, the overview, and the CSV export.
"Undo last" undoes the last exclusion, and pressing it repeatedly walks back
through them in reverse order. Changes take effect in the views at once but
reach the sidecars only when "Save Curation" is pressed, because those files are an
analysis input — GUI03 aggregates over what it says — and a mis-click should
not rewrite it on its own. Leaving a dataset with unsaved changes (opening
another bundle or closing the window) offers to save, discard, or cancel, so
the choice is never made silently. Since GUI01 opens a new window at each
press, one bundle can be open in two windows: a save over sidecars that another
window wrote after this one loaded them asks before overwriting, and opening
the bundle again loads what was written. This is
what makes a dense network analyzable at all — nearly every fiber there touches
a crossing, so no automatic filter can separate debris and scan-line artifacts
from real fibrils. Exclusions are written to `<stem>_excluded.json` beside the
bundle, so they survive the session, travel with the data, and can be audited or
edited outside the app. Each exclusion records an anchor pixel on the excluded
fiber's track rather than its row number, because turning fiber connection on or
off renumbers the list while the pixel keeps its meaning. "Exclusion settings" opens a
window listing them, where any one or all of them can be restored.

"Exclude non-isolated" is the bulk counterpart of "Exclude selected": it excludes, in one
press, every fiber whose whole length could not be measured
(`afm_nanofiber_analyzer.measure.isolated_fiber_flags`) — one that touches another fiber somewhere
along its path, one that runs off the edge of the scan, or one the connector
can see a continuation past. A fiber cut where it crosses another one has a
truncated length rather than a short one, so leaving those fragments in the
population biases length statistics low. The fibers that remain are not an
unbiased sample of fiber lengths either: among straight segments placed at
random, the median length of the isolated ones was 9 % to 23 % below that of
all of them, the more so the denser the scene
([Evaluation on particular data](../validation.md) §6.2). The `Kaplan-Meier`
length estimate of Fiber Morphology Statistics uses the cut fibers as well. The excluded fibers are recorded like
any hand-picked exclusion, with the note `not isolated`, so one press of
"Undo last" takes them all back and "Exclusion settings" shows why each one went.

Because this is an exclusion rather than a view filter, the verdict is taken
once, on the fibers as they were traced, and the height filter can then be
applied to the isolated population. Nothing may be connected: isolation is
defined on the fragments as traced, and connection joins a fiber across a
crossing into the network so that it stops being isolated. The two are
alternative answers to fragmentation — measure only what is whole, or make it
whole — so the button reports the precondition instead of taking the
connection apart on its own. In a dense network
most fibers reach a crossing, so a small remainder is the expected outcome
rather than a detection failure. Note that the test is about fiber topology,
not about whether an object is a fiber: a scan-line artifact touches nothing
and survives it, which is what GUI01's stripe-noise screening is for.

The AFM overview carries the same pan/zoom toolbar as the Plot Profiler, plus
a "show whole image" button, a "zoom to selection" button, and a toggle for the fiber
numbers and boxes. Zoom is what makes a dense scan legible: at full view the
per-fiber numbers overlap into noise, and they are also the largest single cost
in a redraw, so switching them off or zooming in (which draws only the numbers
inside the visible region) makes panning noticeably more responsive. Changing
vmin/vmax, a filter, or the display mode keeps the current view; switching the
tick unit or the scan size rescales the axes and resets it. Selecting a fiber
that lies outside a zoomed-in view pans to it without changing the zoom level.
Saving the overview image exports exactly the region on screen.

In the individual-fiber window, the enlarged image keeps an adjustable margin
around the tracked range (default 10 px; 0 restores the tight crop) and marks
that range with a dashed box. The tracked bounding box fits the fiber exactly,
so without a margin both ends of the fiber sit on the frame and the image
cannot show whether tracking stopped at a real end point or where the fiber
crosses a neighbor — the very distinction the two filters above are about. The
margin re-crops the same calibrated image for display only; no measured value
depends on it.
