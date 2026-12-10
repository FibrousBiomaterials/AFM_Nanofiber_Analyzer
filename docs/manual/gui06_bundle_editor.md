# Bundle Editor (GUI06)

Bundle Editor corrects an analysis by hand where the algorithms get it wrong.
It opens one bundle written by Image Preprocessor (GUI01), shows the result of
every analysis stage as a layer, lets the masks, the skeleton and the kinks be
edited, runs single stages again on the edited results, and saves the outcome
as a new bundle that records that a person changed it. The bundle the analysis
wrote is never overwritten. The Details section below describes
every rule.

![Bundle Editor zoomed in on a kink: the kink chosen with Kink: Edit is
circled, with the two arms that set its angle drawn in the color of the kinks;
the status bar under the image gives its interior angle, and the layer list
and an overview of the whole image are on the right.](images/gui06.png)

## Opening a bundle

Press **Open Bundle…**, or **Open in GUI06** in Image Preprocessor (GUI01).
Only a bundle of the current format can be edited; an older one is shown, and
is analyzed again in GUI01 to be edited.

Some layers need the raw height data, which the bundle holds only when GUI01's
**Save original data during analysis** was on. Otherwise it is read from the
input file the bundle records, when a file of that name is in the bundle's
folder and has not changed since the analysis. Without it there is no
**Original data** layer, and **Background-correction mask detection** and
**Background correction** cannot be run again.

## Layers

The layer list on the right holds, from the top: **Kinks** (bends the kink
rule measured but did not judge are drawn hollow), **Centerline**,
**Skeletonized image**, **Binarized image**, **Background-correction mask**,
**Background-corrected image** and **Original data**.

- The checkbox of a row shows or hides the layer, and the slider sets its
  opacity. **Binarized image**, **Background-correction mask** and **Original data** start
  hidden.
- Dragging a row changes the stacking order.
- A layer marked **Stale** is computed from a layer that has changed since,
  and its stage has not been run again.
- The background-corrected image and the original data are drawn in the
  `afmhot` colors, and the kinks in cyan.

## Moving the view

- The mouse wheel zooms, and dragging with the right or middle button moves
  the view, whatever tool is chosen. While the Space key is held, dragging
  with the left button moves the view as well.
- With **Pan** chosen, dragging with the left button moves the view. It is the
  tool chosen when a bundle is opened.
- With **Zoom** chosen, a click zooms in twofold and a right-click zooms out;
  dragging with the left button zooms in on the area enclosed.
- **Show Whole Image** returns to the whole image.
- Under the layer list is an overview of the background-corrected image.
  While zoomed in, a frame on it shows the part in view; dragging the frame
  moves the view, and a click outside it centers the view there.

The status bar under the image shows messages on the left, and the pixel under
the pointer with its background-corrected height on the right. Why a click was
refused (a hidden layer, for instance) is shown in orange.

## Editing

Click the name of a layer to edit it. **Kinks**, **Skeletonized image**,
**Binarized image** and **Background-correction mask** can be edited; the other layers are
shown only. The tools available depend on the layer:

| Layer | Tools |
|---|---|
| **Background-correction mask**, **Binarized image** | **Pencil** adds the pixels dragged over; **Eraser** removes them. |
| **Skeletonized image** | **Eraser** only, so that its lines stay one pixel wide. |
| **Kinks** | **Add**, **Erase**, **Move** and **Edit** after **Kink:**. |

- Over the image, the shape of the pointer shows the tool chosen. Where the
  tool cannot act (the layer edited is hidden, for instance) it shows a
  no-entry shape.
- **Brush size (px)** sets the width of the pencil and the eraser, 1 to 99
  pixels. Over the image, the `[` key makes it one pixel thinner and the `]`
  key one pixel thicker.
- With the pencil or the eraser chosen, the pointer is replaced by the outline
  of the pixels one click paints. The brush is placed on the pixel grid: on the
  center of the pixel under the pointer for an odd size, on the nearest pixel
  corner for an even one, so a brush of one size always has the same shape and
  moves one pixel at a time.
- Kinks are placed on the skeleton pixels of a fiber. **Kink: Erase** also
  removes a hollow mark (a bend that was not judged).
- **Kink: Edit**: click a kink to show, in the color of the kinks, the two end
  points that set its angle, and drag them along the skeleton. A kink the
  analysis found keeps the analysis's angle, with its end points drawn dashed,
  until one of them is moved.
- **Undo** (Ctrl+Z) and **Redo** (Ctrl+Y) on the top row step one at a time
  through brush strokes, kink edits, settings changes and stages run again.
  Their tooltips name the change each acts on next.

## Running stages again

The buttons after **Re-run** run one stage again on the results as they stand:

| Button | Computes from |
|---|---|
| **Background-correction mask detection…** | The original data. |
| **Background correction…** | The original data, with the current background-correction mask (the `tophat` method uses none). |
| **Binarization…** | The background-corrected image. |
| **Skeletonization** | The binarized image. |
| **Kink detection** | The skeletonized and the background-corrected image. |

**Background-correction mask detection…**, **Background correction…** and **Binarization…**
open the settings of their stage. **Run** runs the stage again with them, and
**Cancel** changes nothing. When the stage would replace a result changed by
hand, the dialog says so at the top.

- Background correction uses the current background-correction mask, so the settings that
  detect the background-correction mask are in the **Background-correction mask detection…** dialog, not in
  **Background correction…**. When a method that uses a mask has no ridge
  mask, the mask is detected with the settings of **Background-correction mask detection…**.
- **Save Settings** saves every setting to a JSON file in the format GUI01
  saves, which GUI01's **Load Settings** reads as it is.
- **Load Settings** reads, from a settings or `_param.json` JSON file, the
  fields of that dialog only. A retired method name (`inpaint`) is read as its
  current name, and a removed method (`spline2d`) is reported and not read.
- **Restore Analysis Values** puts the settings of the dialog back to the
  values the bundle was analyzed with.

**Skeletonization** and **Kink detection** ask every time before they run,
naming the result replaced, whether changes made by hand are lost, and which
layers become stale (**Undo** brings back the state before the run).

## Saving

- **Save As…** (Ctrl+Shift+S) saves a bundle and its `_param.json` under a
  name of your choice, by default the opened bundle's name followed by
  `_edited`, and then opens the saved bundle.
- **Save** (Ctrl+S) saves over the opened bundle, after asking, when that
  bundle is an edited one and something has changed. While a bundle written by
  the analysis is open, Ctrl+S opens **Save As…** instead.
- **Editor (optional)** records a name in the saved bundle as the person who
  edited it.
- Layers still marked **Stale** can be saved after a confirmation, and the
  saved bundle records which ones they are.

The saved bundle is read by the other tools and `cli.py` like any bundle.
**Save Log** saves the log as a text file.

## Details

The layers are, from the top, the kinks (with the bends the kink rule measured
and did not judge, drawn hollow), the centerlines, the skeletonized image, the
binarized image, the background-correction mask, the background-corrected image and the
original data; the binarized image, the background-correction mask and the original data start
hidden. Each row of the layer list has a checkbox that shows or hides the
layer and an opacity slider, and dragging a row changes the stacking order.
Height images are drawn in the `afmhot` colors, and a mask is drawn in one
color where it is set and is transparent elsewhere. The mouse wheel zooms,
dragging with the right or middle button moves the view, and "Show Whole
Image" returns to the full image. The overview shows the background-corrected
image whichever layers are shown, and the center of the view is kept within
the image.

The background-correction mask is the fiber mask the background calibration excludes from its
fill (`trendfill` and `spline1d`; `tophat` uses none). A bundle written by
GUI01 does not store it, and stores the original data only when "Save original
data during analysis" was on. The original data is taken from the bundle's
`original` key or, without one, from the input file the bundle records, when a
file of that name is in the bundle's folder; a file whose SHA-256 digest
differs from the recorded one is refused. The background-correction mask is then obtained by
repeating the background calibration with the recorded settings, and the log
says when the repeated calibration does not reproduce the stored `calibrated`
image, because the mask shown is then not the one the analysis used. Without
the original data its layer is left out, the background-correction mask cannot be detected
again, and the background calibration cannot be run again.

Clicking the name of a layer makes it the one the tools act on. The kinks, the
skeletonized image, the binarized image and the background-correction mask can be edited; the
original data, the background-corrected image and the centerlines are shown
only. "Pencil" adds the pixels dragged over to the background-correction mask or the binarized
image and "Eraser" removes them, with a brush a whole number of pixels from 1
to 99 across. The brush is centered on the pixel under the pointer for an odd
size and on the nearest pixel corner for an even one, and paints the pixels
whose centers lie within half its size of that center. The skeletonized image
takes the eraser only, so that its lines stay one pixel
wide. After the skeleton changes, the fibers are traced again in the
background. "Undo" and "Redo" step through every change, including a stage
that was run again and a change of settings.

Kinks are added, erased and moved on the skeleton pixels of a traced fiber,
which is where a bundle stores them; the first and last pixel of a fiber take
none. "Kink: Erase" also removes a bend the kink rule did not judge, and a
kink added on such a bend replaces it. "Kink: Edit" shows, in the color of the
kinks, the two end points that set the angle of the kink that is clicked, and they are dragged
along the skeleton. The angle is the one between two arms, measured on the
centerline: each arm starts half an apparent width W from the kink (nearer
when its end point is closer than W) and runs to its end point. The end points
start 1.5 W from the kink, or at the end of the fiber or at the next kink or
unjudged bend when that comes first. A kink the analysis found keeps the angle
and the excess turning the kink rule stored (`ka`, `ke`) until one of its end
points is moved; its end points are drawn dashed until then. For a kink whose
angle was set by its end points, `ka` is the angle between the arms and `ke`
is π minus it. The two angles are defined differently, so the saved bundle
lists the kinks of the second kind (`kink_arms`, see Data Format).

The buttons after "Re-run" run one stage again on the results as they stand:
"Background-correction mask detection" (from the original data), "Background correction" (from
the original data, with the current background-correction mask for the methods that use one),
"Binarization" (from the background-corrected image), "Skeletonization" (from
the binarized image) and "Kink detection" (from the skeletonized and the
background-corrected image). The buttons of background-correction mask detection, background
correction and binarization open the parameters of their stage, and "Run"
changes them and runs the stage again. The parameters are the ones GUI01
offers for the stage, except that those of background correction that detect
the background-correction mask (`threshold_factor`, `fiber_detect_factor`,
`noise_detect_factor`, `mask_dilation`, `min_mask_component_area`) are in the
dialog of background-correction mask detection: background correction run again uses the
current background-correction mask in place of the one they would detect. Skeletonization and
kink detection ask every time before they run. A result is marked "Stale" in
the layer list when something it is computed from has changed and its stage
has not been run since.

"Save As…" (Ctrl+Shift+S) writes a bundle and its `_param.json` under a name
of the user's choice, by default the opened bundle's name followed by
`_edited`, and then opens the saved bundle. "Save" (Ctrl+S) writes the edits
over the opened bundle, after a confirmation, when that bundle is an edited
one, including one just saved, and something has changed since it was opened
or saved; the bundle the analysis wrote is never saved over, and while it is
being edited Ctrl+S opens "Save As…" instead. Only a bundle of the current format can be edited; an
older one is shown, and is analyzed again in GUI01 to be edited. The saved
bundle has the array keys of a GUI01 bundle, with the branch points and end
points of the skeleton as edited, so the other tools and `cli.py` read it as
they read any bundle; they do not mark it as edited. Its metadata records the
edit (`manual_edit`, see Data Format), with the name entered under "Editor
(optional)" when there is one. Results still marked "Stale" can be saved after
a confirmation, and the record names them.

GUI03 and GUI04 keep a kink placed by hand on a fiber they take from the
bundle as stored. They judge the kinks again by the kink rule on a track the
bundle does not contain — a fibril reconnected from fragments, or a sub-fiber
cut out by the height filter — so a kink placed by hand on such a fiber is not
carried over.
