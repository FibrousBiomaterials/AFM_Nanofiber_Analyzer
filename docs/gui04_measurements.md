# GUI04 fiber measurements

This page explains what GUI04 (`guis/GUI04_Tracking_fiber.py`) computes after
it opens a `.b2z` bundle: the centerline each fiber is drawn and measured along, and
every number in the fiber table, the fiber detail window, and the
fiber-connection dialog. It quotes the code that does each step, so a reader can
check a value in a figure caption against the computation that produced it.

The four preprocessing stages that write the bundle — background calibration,
binarization, skeletonization, and kink detection — are explained in
[Analysis algorithms](algorithms.md). This page starts where that one ends. The
kink rule itself is explained there (§4.3–§4.6) and only its use is covered here.

## How to read the code excerpts

Every code block starts with a header naming where it comes from:

```text
# source: afm_nanofiber_analyzer/measure.py::compute_fiber_stats
```

That is the file and the function, method (`Class.method`), or module constant
the code belongs to. A header may list several constants of one file, separated
by commas. A line holding only `...` marks omitted code. Comments and blank rows
are left out of the excerpts, and method bodies are shown without their
indentation. To read the code with its comments, open the named symbol.

These excerpts cannot silently go out of date. `scripts/check_gui04_docs.py`
checks every excerpt, line for line, against the symbol it names. It also
fingerprints each quoted symbol with comments and docstrings removed. A change
to what one of them computes fails the check until this page has been reread and
the fingerprints refreshed (see §6).

## Conventions

| Quantity | Unit | Notes |
|---|---|---|
| Centerline coordinates `Fiber.xtrack`, `Fiber.ytrack` | px, relative to the fiber's bounding box | The box origin is `Fiber.data[0]`, `Fiber.data[1]` in the analysis array. The coordinates are fractional. |
| Skeleton-track coordinates `Fiber.skeleton_xtrack`, `Fiber.skeleton_ytrack` | px, relative to the fiber's bounding box | Integer pixel coordinates. |
| Distance along the centerline `Fiber.horizon` | nm | Cumulative, starting at 0. |
| Height `Fiber.height` | nm | Background-corrected height, with the substrate at 0 nm. |
| Apparent width W | px internally, nm in the table | See §2.1. |
| Curvature | rad/µm | See §3.6. |
| Kink density | 1/µm | See §3.9. |
| Connection distance | px | Measured between skeleton pixels, see §5.1. |

**Centerline and skeleton track.** This page distinguishes two coordinate
sequences along a fiber by these names, and always names the one it means.

- **Skeleton track**: the pixels of the skeletonized image (the bundle's
  `skeletonized`) that form one fiber, as integer coordinates ordered from one
  end to the other. They are held in `Fiber.skeleton_xtrack` /
  `Fiber.skeleton_ytrack` and returned by `fiber.skeleton_track`. They identify
  the fiber and are never drawn or measured (§1.3).
- **Centerline**: one point per skeleton-track point, placed by the method the
  analysis chose (`ProcParams.centerline_method`, recorded in the bundle). The
  default moves each skeleton-track point to the half-maximum midpoint of the
  height cross-section, as fractional coordinates (§2); the other methods are
  in §2.8. It is held in `Fiber.xtrack` / `Fiber.ytrack`, and the fiber is
  drawn and every value is measured along it.

A bundle of format 1.0 has no centerline: `Fiber.xtrack` / `Fiber.ytrack` hold
the skeleton track itself (§1.2). For such a bundle, read "centerline" on this
page as "the skeleton track held in `Fiber.xtrack` / `Fiber.ytrack`". Where the
computation differs, the difference is stated (§2.7, §3.5).

**Pixel size.** Every physical length on this page uses the pixel size that
`measure.measure_bundle` works out from the scan size. By default the scan
size is the one recorded in the bundle (`spatial_calibration`). GUI04 passes the
X and Y scan sizes from its scale fields instead, and a blank Y reuses X.
Opening a dataset sets the fields to the recorded scan size, or asks for one
when the bundle records none; a scale the user then commits in the fields is
used until the dataset is opened again. When its Y/X ratio differs from the
recorded one, GUI04 warns that the centerline and the kinks stay in the
geometry they were placed in (§1.2), so lengths and kinks rest on different
aspect ratios. The
analysis arrays are one pixel smaller than the raw scan on each axis (see
[Analysis algorithms](algorithms.md), *Conventions*), so the divisor is the
array size plus one. That division is `bundle_schema.pixel_size_nm`, which the
analysis pipeline also uses when it records the scan size of an analysis of
part of the scan's rows, so such a crop and the whole image measure with the
same pixel size:

```python
# source: afm_nanofiber_analyzer/bundle_schema.py::pixel_size_nm
return float(scan_size_um) * 1000.0 / (int(stored_pixels) + 1)
```

```python
# source: afm_nanofiber_analyzer/measure.py::measure_bundle
data, meta = _load_validated_arrays(
    bundle_path, TRACKING_BUNDLE_KEYS, optional=_TRACKING_OPTIONAL_KEYS,
)
...
height_px, width_px = data["calibrated"].shape
x_size_per_pixel = pixel_size_nm(scale_um, width_px)
y_size_per_pixel = pixel_size_nm(scale_y_um, height_px)
...
fragments = image.fibers_in_image_parallel(
    max_workers=max_workers,
    progress_cb=progress_cb,
)
...
result = curate_fibers(
    image,
    fragments,
    exclude_anchors=exclude_anchors,
    plan=plan,
)
```

`curate_fibers` applies the user's saved exclusions to the traced fragments.
It then applies the saved connection plan to the fragments that remain (§5).
The fibers it returns are the rows of the fiber table, so the table shows
the kinks the bundle stores and every fiber.

The fiber CSV writes on every row the scan sizes the lengths were measured at
(`scale_x_um`, `scale_y_um`, in µm) and `scale_source`, which `measure_bundle`
sets to `recorded` when both equal the scan size the bundle records and to
`entered` otherwise, so a file says whether its lengths can be reproduced from
the bundle alone:

```python
# source: afm_nanofiber_analyzer/measure.py::measure_bundle
scale_source = (
    SCALE_SOURCE_RECORDED
    if recorded is not None
    and math.isclose(scale_um, recorded[0], rel_tol=1e-9)
    and math.isclose(scale_y_um, recorded[1], rel_tol=1e-9)
    else SCALE_SOURCE_ENTERED
)
```

## 1. From a bundle to fibers

### 1.1 One traced component per fiber

`FiberTrackingImage` never re-runs a preprocessing stage. It reads the
`calibrated`, `skeletonized`, `bp`, `ep`, `kp` and `ka` arrays of the bundle, plus
`up` and `ke` when the bundle has them. It cuts the skeleton at every branch
point and keeps each remaining connected component as one fiber. This is the
same cleanup kink detection used ([Analysis algorithms](algorithms.md) §4.1).
Each component is then passed to `_build_fiber`.

### 1.2 Whether a fiber is built on the centerline or the skeleton track

A bundle of format 1.2 records which centerline its kinks were judged on
(`bundle_schema.CENTERLINE_KEY`), and GUI04 builds its fibers on that
centerline. A bundle of format 1.1 was judged on the half-maximum centerline,
which it therefore uses. A bundle of format 1.0 had its kinks judged on the
skeleton pixels, so GUI04 keeps the skeleton track for it until the image is
re-analyzed. `bundle_schema.centerline_from_meta` makes this choice from the
bundle's metadata, so the kinks and the coordinates they are drawn on
(centerline or skeleton track) always come from one definition. When the
bundle's centerline is not the default, GUI04 names it in the log, because
nothing else on screen shows which centerline the numbers were measured along.
A bundle of format 1.3 or later also had its centerline placed in physical geometry
(§2), so GUI04 places it again with the pixel aspect of the bundle's recorded
scan size (`bundle_schema.pixel_aspect_from_meta`), not with the scale entered
in its scale fields; an older bundle is placed in pixel geometry, as it was
judged. Likewise a bundle of format 1.4 had its apparent width W (§2.1) read at
the level halfway between each cross-section's base and the first maximum
uphill from the skeleton point,
and a bundle of format 1.1 to 1.3 halfway to the cross-section's overall
maximum; GUI04 places the centerline with the maximum the bundle's format
reads the width from (`bundle_schema.width_peak_from_meta`). A bundle of format
1.5 had W read over a cross-section range that grows with the fiber (§2.1), and
an older one over the fixed ±12 px; GUI04 reads it as the bundle's format did
(`bundle_schema.width_range_adaptive_from_meta`). A bundle of format 1.7 had
each cross-section sampled symmetrically about the skeleton point and climbed
by the rule of §2.3 that does not depend on the direction the fiber was traced
in, and an older one by the rule that prefers one side of the section; GUI04
places the centerline by the bundle's rule
(`bundle_schema.symmetric_section_from_meta`).

```python
# source: afm_nanofiber_analyzer/fiber_tracking_image.py::_build_fiber
y0, x0 = max(int(y) - 1, 0), max(int(x) - 1, 0)
sub_label = label_image[y0: y + h + 1, x0: x + w + 1]
target_image = (sub_label == label).astype(np.uint8)
xtrack_local, ytrack_local = imp_tools.tracking(target_image)
xtrack_prcimg = xtrack_local + x0
ytrack_prcimg = ytrack_local + y0
fiber_image = cal[y: y + h, x: x + w].copy()
if is_placed_line(centerline):
    placed = place_centerline(
        cal, xtrack_prcimg, ytrack_prcimg, branch_points,
        method=centerline, aspect=pixel_aspect, width_peak=width_peak,
        width_adaptive=width_adaptive, symmetric_section=symmetric_section,
    )
    xtrack = placed.x - x
    ytrack = placed.y - y
    if is_pixel_chain_line(centerline):
        horizon = imp_tools.convert_track_to_distance(
            xtrack, ytrack, size_per_pixel, y_size_per_pixel,
        )
    else:
        horizon = polyline_distance(
            xtrack, ytrack, size_per_pixel, y_size_per_pixel,
        )
    height = placed.crest
    skeleton_xtrack = xtrack_prcimg - x
    skeleton_ytrack = ytrack_prcimg - y
    width_px = placed.width_px
    width_measured = placed.width_measured
    line_reliable = placed.reliable
else:
    xtrack = xtrack_prcimg - x
    ytrack = ytrack_prcimg - y
    horizon = imp_tools.convert_track_to_distance(
        xtrack, ytrack, size_per_pixel, y_size_per_pixel,
    )
    height = cal[ytrack_prcimg, xtrack_prcimg]
...
for i, (px, py) in enumerate(zip(xtrack_prcimg.tolist(), ytrack_prcimg.tolist())):
    if (px, py) in kink_set:
        kink_indices.append(i)
    if (px, py) in dp_set:
        decomposed_point_indices.append(i)
    if (px, py) in ep_set:
        ep_indices.append(i)
    if (px, py) in unjudged:
        unjudged_indices.append(i)
```

`imp_tools.tracking` walks the component from one end to the other and returns
its pixels in order. It is run on the component's bounding box (`x`, `y`, `w`,
`h`) grown by one pixel and clipped to the image, and the corner of that region
(`x0`, `y0`) is added to the coordinates it returns, which gives
`xtrack_prcimg` / `ytrack_prcimg` in the coordinates of the whole image.
The centerline has exactly one point per skeleton pixel,
so index `i` refers to the same place on the centerline and on the skeleton
track. That is why the kinks, endpoints, and unjudged bends stored at skeleton
pixels in the bundle can be looked up by skeleton coordinate and then drawn at
the same index on the centerline.

### 1.3 Identity and geometry are kept apart

A fiber carries both an index-aligned centerline and skeleton track.
`Fiber.xtrack` / `Fiber.ytrack` is the centerline that is drawn and measured.
`Fiber.skeleton_xtrack` / `Fiber.skeleton_ytrack` holds the skeleton track the
centerline was placed from, and `fiber.skeleton_track`
returns them. Everything that **identifies** a fiber reads the skeleton pixels:
exclusion and connection anchors, the connection search (§5.1), and the
branch-point and frame tests. The skeleton changes only when the image is
re-analyzed. The centerline moves whenever the way it is estimated changes, and
keying identity on it would detach the saved sidecars.

## 2. The centerline

A skeleton is the medial axis of the binarized mask. The mask boundary is a
threshold contour, so it shifts with the background residual and with nearby
objects, and the 8-connected pixel chain adds a staircase on top of that. The
half-maximum centerline instead places each skeleton point on the fiber's own
height cross-section. The reasoning behind this definition is in
[Analysis algorithms](algorithms.md) §4.2, and why it was chosen and its
accuracy on synthetic scans are in [Evaluation on particular data](validation.md)
§4.2. This section follows the code.

`centerline.place_centerline` measures the width, then places the centerline:

```python
# source: afm_nanofiber_analyzer/centerline.py::place_centerline
width, measured = measure_apparent_width(
    height, x, y, return_measured=True, aspect=aspect, peak=width_peak,
    adaptive_range=width_adaptive, symmetric_section=symmetric_section)
lx, ly, reliable, crest = _refine(
    height, x, y, width, branch_points, method, aspect, symmetric_section)
return CenterlineResult(lx, ly, float(width), bool(measured), reliable, crest)
```

`aspect` is the Y pixel size over the X pixel size
(`bundle_schema.pixel_aspect`). Both functions multiply every Y coordinate by it
before computing a direction or a distance, and divide by it again where they
read the height image at a pixel row, so on a scan whose X and Y pixel sizes
differ the normals are perpendicular to the fiber on the specimen. All lengths
below, W included, are therefore in X pixels; with square pixels `aspect` is 1
and nothing changes.

§2.1–§2.7 follow the default method, `half_max_025w`. The other methods share
everything but the position estimator and are described in §2.8.

Every length used to place the centerline is a multiple of the apparent width W, so
the procedure means the same thing at any pixel size:

```python
# source: afm_nanofiber_analyzer/centerline.py::_WIDTH_SEARCH_PX, _WIDTH_STEP_PX, _WIDTH_RANGE_MIN_WIDTHS, _WIDTH_RANGE_WIDTHS, _WIDTH_SEARCH_MAX_PX, _WIDTH_SECOND_CREST_FRAC, _WIDTH_TANGENT_HALF, FALLBACK_WIDTH_PX, _MIN_WIDTH_PX, _CREST_WINDOW_WIDTHS, _FRAME_SIGMA_WIDTHS, _CREST_REACH_WIDTHS, _HALF_MAX_REACH_WIDTHS, _MAX_SECTION_WIDTHS, _OFFSET_SMOOTH_WIDTHS, _JUNCTION_WIDTHS, _MIN_CREST_AMPLITUDE_FRAC
_WIDTH_SEARCH_PX = 12.0
_WIDTH_STEP_PX = 0.25
_WIDTH_RANGE_MIN_WIDTHS = 1.25
_WIDTH_RANGE_WIDTHS = 2.0
_WIDTH_SEARCH_MAX_PX = 96.0
_WIDTH_SECOND_CREST_FRAC = 0.1
_WIDTH_TANGENT_HALF = 3
FALLBACK_WIDTH_PX = 8.0
_MIN_WIDTH_PX = 2.0
_CREST_WINDOW_WIDTHS = 0.25
_FRAME_SIGMA_WIDTHS = 0.25
_CREST_REACH_WIDTHS = 0.75
_HALF_MAX_REACH_WIDTHS = 1.5
_MAX_SECTION_WIDTHS = 1.5
_OFFSET_SMOOTH_WIDTHS = 0.25
_JUNCTION_WIDTHS = 1.0
_MIN_CREST_AMPLITUDE_FRAC = 0.25
```

The first five are in pixels or plain ratios: they set how far and how
finely the width profile is sampled, not a property of the fiber, and the sixth
is the rise in a profile that counts as a second crest (§2.1).
`FALLBACK_WIDTH_PX` and `_MIN_WIDTH_PX` are pixel counts as well, the width used when none can be measured and the
smallest width used (§2.1).

### 2.1 Apparent width W

`centerline.measure_apparent_width` reads the fiber's full width at half maximum
from the **height** image. It does not use the binarized mask.

```python
# source: afm_nanofiber_analyzer/centerline.py::measure_apparent_width, _width_in_range
if peak not in WIDTH_PEAKS:
    raise ValueError(f"peak must be one of {WIDTH_PEAKS}, got {peak!r}")
x = np.asarray(xtrack, dtype=np.float64)
y = np.asarray(ytrack, dtype=np.float64) * float(aspect)
if x.size < 2 or height is None:
    return (FALLBACK_WIDTH_PX, False) if return_measured else FALLBACK_WIDTH_PX
search = _WIDTH_SEARCH_PX
width, _single = _width_in_range(height, x, y, aspect, peak, search,
                                 symmetric_section)
while (adaptive_range and width is not None and search < _WIDTH_SEARCH_MAX_PX
       and search < _WIDTH_RANGE_MIN_WIDTHS * width):
    search = min(_WIDTH_SEARCH_MAX_PX,
                 max(_WIDTH_RANGE_WIDTHS * width, search + _WIDTH_STEP_PX))
    wider, single = _width_in_range(height, x, y, aspect, peak, search,
                                    symmetric_section)
    if wider is None or single < 0.5:
        break
    width = wider
if width is None:
    return (FALLBACK_WIDTH_PX, False) if return_measured else FALLBACK_WIDTH_PX
return (width, True) if return_measured else width
...
tx, ty = _unit_tangents(x, y, _WIDTH_TANGENT_HALF)
nx, ny = -ty, tx
offsets = np.arange(-search, search + 1e-9, _WIDTH_STEP_PX)
profiles = _bilinear(
    np.asarray(height, dtype=np.float64),
    (y[:, None] + ny[:, None] * offsets[None, :]) / float(aspect),
    x[:, None] + nx[:, None] * offsets[None, :],
)
centre = offsets.size // 2
if peak == WIDTH_PEAK_NEAREST:
    top = profiles[np.arange(x.size),
                   _climb_to_maximum(profiles, centre, symmetric_section)]
else:
    top = profiles.max(axis=1)
base = np.percentile(profiles, 10.0, axis=1)
level = base + 0.5 * (top - base)
above = profiles >= level[:, None]
left_of_centre = above[:, :centre][:, ::-1]
right_of_centre = above[:, centre + 1:]
lo = centre - np.where(left_of_centre.all(axis=1), left_of_centre.shape[1],
                       np.argmin(left_of_centre, axis=1))
hi = centre + np.where(right_of_centre.all(axis=1), right_of_centre.shape[1],
                       np.argmin(right_of_centre, axis=1))
widths = offsets[hi] - offsets[lo]
usable = (lo > 0) & (hi < offsets.size - 1)
if peak == WIDTH_PEAK_NEAREST:
    usable &= above[:, centre]
if usable.sum() < max(1, x.size // 2):
    return None, 0.0
rows = np.flatnonzero(usable)
run_profiles = profiles[rows]
cols = np.arange(offsets.size)[None, :]
in_run = (cols >= lo[rows, None]) & (cols <= hi[rows, None])
peak_at = np.argmax(np.where(in_run, run_profiles, -np.inf), axis=1)[:, None]
tol = _WIDTH_SECOND_CREST_FRAC * (top[rows] - base[rows])
rightward = in_run & (cols >= peak_at)
leftward = in_run & (cols <= peak_at)
low_right = np.minimum.accumulate(
    np.where(rightward, run_profiles, np.inf), axis=1)
low_left = np.minimum.accumulate(
    np.where(leftward, run_profiles, np.inf)[:, ::-1], axis=1)[:, ::-1]
rise_right = np.max(np.where(rightward, run_profiles - low_right, -np.inf),
                    axis=1)
rise_left = np.max(np.where(leftward, run_profiles - low_left, -np.inf),
                   axis=1)
single = int(np.count_nonzero((rise_right <= tol) & (rise_left <= tol)))
single_frac = single / float(usable.sum())
width = float(np.median(widths[usable]))
if not np.isfinite(width) or width <= 0.0:
    return None, single_frac
return max(width, _MIN_WIDTH_PX), single_frac
```

What these steps measure, and why the width is read this way, is explained in
[Analysis algorithms](algorithms.md) §4.2, step 1. In the code, the normal comes
from `_unit_tangents` over ±3 points of the skeleton track; `offsets` samples
each profile every 0.25 px out to `search`; `base` is the 10th percentile of
each profile and `top` the maximum `_climb_to_maximum` climbs to (§2.3); the run
above `level` is grown outward from the skeleton point; and W is the median of
the runs over the `usable` points. A run that reaches the end of the range is
not usable, and when `top` comes from the climb, neither is a skeleton point
that lies below `level` (`usable &= above[:, centre]`): its run is grown from
its neighbours and would not be this fiber's width. The `while` loop reads the
profiles again over 2 W (at most 96 px) while the range is shorter than
1.25 W, and keeps the longer reading only while at least half the usable
sections hold a single crest (`single`). A bundle of format 1.1 to 1.3 is read
with the profile's highest sample (`centerline.WIDTH_PEAK_GLOBAL`), and one of
format 1.4 or older over the fixed ±12 px, as each was judged (§1.2).

If fewer than half the points are usable, or the median is zero or not finite,
`FALLBACK_WIDTH_PX` (8 px) is used instead. A fiber measured narrower than
`_MIN_WIDTH_PX` (2 px) is given 2 px: the fallback would scale its kink rule
by several times its own width, and the measured value would shrink the rule's
window to one step of the pixel staircase. The substitution is reported:
`CenterlineResult.width_measured` is `False`, and GUI04 leaves the fiber's
`W (nm)` cell blank (§3.10).

### 2.2 The frame: a smoothed copy that only supplies directions

`centerline._refine` first smooths a copy of the skeleton track with a Gaussian
of $\sigma = W/4$, measured in skeleton-track points. Padding each end by linear
extrapolation keeps a straight end from being pulled inward. This smoothed copy,
the *frame*, supplies only the normal each point may move along and the base
its sideways offset is measured from. No point is ever moved to the smoothed
position, which would round off real corners.

```python
# source: afm_nanofiber_analyzer/centerline.py::_refine
a = float(aspect)
y = y * a
width = float(width_px)
mean_step = max(float(np.hypot(np.diff(x), np.diff(y)).mean()), 1e-9)
wide = method == HALF_MAX_05W_CENTERLINE
frame_widths = _WIDE_SMOOTH_WIDTHS if wide else _FRAME_SIGMA_WIDTHS
offset_widths = _WIDE_SMOOTH_WIDTHS if wide else _OFFSET_SMOOTH_WIDTHS
sigma = frame_widths * width / mean_step
fx = _smooth_extrapolated(x, sigma)
fy = _smooth_extrapolated(y, sigma)
tx = np.gradient(fx)
ty = np.gradient(fy)
norm = np.hypot(tx, ty)
norm[norm == 0.0] = 1.0
nx, ny = -ty / norm, tx / norm
reach = _CREST_REACH_WIDTHS * width
half_reach = _HALF_MAX_REACH_WIDTHS * width
if symmetric_section:
    half_grid = np.arange(0.0, reach + half_reach + 1e-9, _WIDTH_STEP_PX)
    s = np.concatenate((-half_grid[:0:-1], half_grid))
else:
    s = np.arange(-(reach + half_reach), reach + half_reach + 1e-9, _WIDTH_STEP_PX)
ns = s.size
prof = _bilinear(img, (fy[:, None] + ny[:, None] * s[None, :]) / a,
                 fx[:, None] + nx[:, None] * s[None, :])
```

`prof[i, :]` is the cross-section at point $i$, sampled every 0.25 px along the
normal. It extends $\pm(0.75 + 1.5)\,W$ from the frame: 0.75 W in which to find
the section's crest (§2.3), plus 1.5 W beyond it in which to find the half-maximum
crossings. The samples are laid out from the frame point outward, so they
mirror about it: tracing the fiber the other way reverses the normal, and
samples placed differently on the two sides would read the mirrored section at
other offsets. A bundle of format 1.6 or older is sampled from one end of the
range instead, as it was judged (§1.2).

### 2.3 Climbing to the first maximum uphill

From the frame point each section is climbed uphill to the **first** local
maximum it reaches, not to the highest point in reach. This keeps a brighter neighbouring
fiber from capturing the centerline. The climb is `_climb_to_maximum`, the same
one the width measurement of a format 1.4 bundle uses (§2.1).

```python
# source: afm_nanofiber_analyzer/centerline.py::_refine
c = int(np.argmin(np.abs(s)))
k = _climb_to_maximum(prof, c, symmetric_section)
peak = prof[rows, k]
within_reach = np.abs(s[k]) < reach - 0.5 * _WIDTH_STEP_PX
```

```python
# source: afm_nanofiber_analyzer/centerline.py::_climb_to_maximum
n, ns = prof.shape
dif = np.diff(prof, axis=1)
k = np.full(n, c)
rises_right = dif[:, c] > 0
rises_left = dif[:, c - 1] < 0
stop_right = dif[:, c:] <= 0
right_end = np.minimum(
    np.where(stop_right.any(1), stop_right.argmax(1), stop_right.shape[1]) + c, ns - 1)
stop_left = dif[:, :c][:, ::-1] >= 0
left_end = c - np.where(stop_left.any(1), stop_left.argmax(1), c)
if not symmetric:
    k = np.where(rises_right, right_end, k)
    return np.where(~rises_right & rises_left, left_end, k)
rows = np.arange(n)
right_steps = right_end - c
left_steps = c - left_end
right_wins = (right_steps < left_steps) | (
    (right_steps == left_steps) & (prof[rows, right_end] > prof[rows, left_end]))
left_wins = (left_steps < right_steps) | (
    (right_steps == left_steps) & (prof[rows, left_end] > prof[rows, right_end]))
k = np.where(rises_right & (~rises_left | right_wins), right_end, k)
return np.where(rises_left & (~rises_right | left_wins), left_end, k)
```

`k[i]` is the sample index of that maximum and `peak[i]` its height. A maximum
at or beyond 0.75 W from the frame belongs to something else. Such a section is
not `within_reach` and is not used to place the centerline.

When the section rises on both sides of the frame point, so that the point lies
in a valley between two maxima, the climb goes to the nearer maximum, and to the
higher one when both are equally near; a section exactly symmetric about the
point stays there. Tracing the fiber the other way reverses the normal and
mirrors every section, so a rule that preferred one side would move the
centerline, and every curvature and kink read from it, with the direction the
fiber happened to be traced in. A bundle of format 1.6 or older climbs toward
the higher sample index in that case, the rule it was judged with (§1.2).

### 2.4 The half-maximum midpoint

On each side of the maximum, the lowest sample within 1.5 W is taken. The base
is the lower of these two minima, and the level is halfway between the base and
the peak. The crossing on each side is
the sample nearest the maximum that lies below that level, refined to a
sub-sample position by linear interpolation. The centerline point is placed at
the midpoint of the two crossings.

```python
# source: afm_nanofiber_analyzer/centerline.py::_refine
window = np.abs(s[None, :] - s[k][:, None]) <= half_reach
left = window & (col < k[:, None])
right = window & (col > k[:, None])
left_min = np.where(left, prof, np.inf).min(1)
right_min = np.where(right, prof, np.inf).min(1)
left_min = np.where(np.isfinite(left_min), left_min, peak)
right_min = np.where(np.isfinite(right_min), right_min, peak)
base = np.minimum(left_min, right_min)
amplitude = peak - base
level = base + 0.5 * amplitude
below = prof < level[:, None]
li = np.where(left & below, col, -1).max(1)
ri = np.where(right & below, col, ns).min(1)
resolved = within_reach & (li >= 0) & (ri < ns) & (amplitude > 0)
offset = s[k].astype(np.float64)
r = np.nonzero(resolved)[0]
if r.size:
    jl = li[r]
    pl0 = prof[r, jl]
    pl1 = prof[r, jl + 1]
    xl = s[jl] + (level[r] - pl0) / np.where(pl1 != pl0, pl1 - pl0, 1.0) * _WIDTH_STEP_PX
    jr = ri[r]
    pr0 = prof[r, jr - 1]
    pr1 = prof[r, jr]
    xr = s[jr - 1] + (pr0 - level[r]) / np.where(pr0 != pr1, pr0 - pr1, 1.0) * _WIDTH_STEP_PX
    offset[r] = 0.5 * (xl + xr)
    owns = (xl <= 0.0) & (xr >= 0.0)
    narrow = (xr - xl) <= _MAX_SECTION_WIDTHS * width
    resolved[r[~(owns & narrow)]] = False
```

So the offset of a resolved point is

$$
\text{offset}_i = \tfrac{1}{2}\,(x_{\text{L},i} + x_{\text{R},i}),
$$

measured along the normal from the frame. It is read on the steep flanks, where
noise moves a crossing least, not on the flat top.

After placement, a section is still rejected in two cases. If the frame point
lies outside its half-maximum run (`owns`), the section is not the one the
skeleton track lies on. If the run is wider than 1.5 W (`narrow`), two fibers are lying
side by side.

### 2.5 Reliable points and interpolated offsets

A point counts as **reliable** only if its section located this one fiber. A
resolved section must also have an amplitude of at least a quarter of the
skeleton track's median resolved amplitude, and must lie more than 1 W from every branch
point:

```python
# source: afm_nanofiber_analyzer/centerline.py::_refine
typical = float(np.median(amplitude[resolved])) if resolved.any() else float(np.median(amplitude))
weight = (resolved & (amplitude >= _MIN_CREST_AMPLITUDE_FRAC * typical)).astype(np.float64)
...
if branch_points is not None:
    mask = np.asarray(branch_points)
    radius = _JUNCTION_WIDTHS * width
...
    weight[d2 < radius * radius] = 0.0
lam = (offset_widths * width / mean_step) ** 2
lateral = np.clip(_whittaker_first_order(offset, weight, lam), -reach, reach)
reliable = weight > 0.0
```

The offsets are then joined along the skeleton track by a weighted first-order
Whittaker smoother (Whittaker, 1922, *Proc. Edinburgh Math. Soc.* 41, 63–75;
Eilers, 2003, *Anal. Chem.* 75(14), 3631–3636), in which unreliable points have
zero weight:

$$
\min_z \; \sum_i w_i\,(z_i - \text{offset}_i)^2 \;+\; \lambda \sum_i (z_{i+1} - z_i)^2,
\qquad \lambda = \left(\frac{W/4}{\overline{\Delta s}}\right)^2
$$

```python
# source: afm_nanofiber_analyzer/centerline.py::_whittaker_first_order
n = target.size
if n == 1:
    return target.astype(np.float64).copy()
main = weight + 1e-6 + lam * np.concatenate([[1.0], np.full(n - 2, 2.0), [1.0]])
off = np.full(n - 1, -lam)
return _solve_tridiagonal(off, main, off, weight * target)
```

A first-order penalty interpolates linearly across a run of unreliable points.
Past the last reliable point it holds the offset constant, so an unreliable end
keeps the offset of the reliable part next to it instead of drifting. The result
is clipped to ±0.75 W. Only the offset is interpolated: the point itself lies on
the frame, the skeleton track smoothed over W/4 (§2.2), shifted by that offset.
The frame keeps the skeleton track's bends, so a kink or a curvature found on an
interpolated run has the shape of the skeleton track, not of the height. That is
what the `reliable` column reports (§3.11).

### 2.6 Crest height

The centerline sits at the half-maximum midpoint, which on an asymmetric
section lies beside the top rather than on it. A height interpolated at the
centerline would read
low. A fiber's height is therefore the **crest** of its section:

```python
# source: afm_nanofiber_analyzer/centerline.py::_refine
near = np.abs(s[None, :] - lateral[:, None]) <= _CREST_WINDOW_WIDTHS * width
crest_near = np.where(near, prof, -np.inf).max(1)
line_x = fx + nx * lateral
line_y = fy + ny * lateral
...
at_line = _bilinear(img, line_y, line_x)
crest_near = np.where(np.isfinite(crest_near), crest_near, at_line)
crest = np.maximum(np.where(reliable, peak, crest_near), at_line)
return line_x, line_y, reliable, crest.astype(np.float64)
```

- A reliable point takes the maximum its section was climbed to, `peak`.
- An interpolated point has no section of its own. It takes the maximum within
  W/4 of the centerline along the normal.
- Either value is raised, if necessary, to the height interpolated at the
  centerline itself. The profile is sampled only every 0.25 px, so this keeps the crest
  from ever reading below the centerline.

`_build_fiber` stores this as `Fiber.height` (§1.2). Every height number on this
page reads it.

### 2.7 Contour length

Before its length is measured, the centerline is kept on the image. At a fiber
that runs off the scan, the frame and the lateral offset can carry the last
points past the outermost pixel centre, where no height was measured, so every
point is clamped to the range of pixel centres. Here the centerline also
returns from X-pixel units to pixel coordinates (`line_y / a`):

```python
# source: afm_nanofiber_analyzer/centerline.py::_refine
line_x = np.clip(line_x, 0.0, img.shape[1] - 1.0)
line_y = np.clip(line_y / a, 0.0, img.shape[0] - 1.0)
```

The points are clamped rather than dropped so that the centerline keeps one
point per skeleton-track point. Without the clamp, the last points of a fiber
leaving the scan could lie outside the image, where no height was measured,
adding contour length that was never measured and widening the individual
view's zoomed image past the edge of the scan.

On the centerline, distance along the fiber is the plain Euclidean length of
the polyline. Each axis is scaled by its own pixel size:

```python
# source: afm_nanofiber_analyzer/centerline.py::polyline_distance
x = np.asarray(xtrack, dtype=np.float64)
y = np.asarray(ytrack, dtype=np.float64)
x_step = float(pixel_step_size)
y_step = x_step if y_pixel_step_size is None else float(y_pixel_step_size)
out = np.zeros(x.size, dtype=np.float64)
if x.size > 1:
    steps = np.hypot(np.diff(x) * x_step, np.diff(y) * y_step)
    out[1:] = np.cumsum(steps)
return out
```

$$
s_j = \sum_{i=1}^{j} \sqrt{\bigl((x_i - x_{i-1})\,p_x\bigr)^2 + \bigl((y_i - y_{i-1})\,p_y\bigr)^2}
$$

This array is `Fiber.horizon`, and the fiber's length is its last element:

```python
# source: afm_nanofiber_analyzer/fiber.py::Fiber.length
@property
def length(self) -> float:
...
    return self.horizon[-1]
```

On the skeleton track of an older bundle, and on the `skeleton_pixels`
centerline (§2.8), which is the same pixel chain,
`imp_tools.convert_track_to_distance` is used instead. Its corrected chain-code
weights, 0.948 per orthogonal step (Kulpa, 1977, *Comput. Graph. Image Process.*
6(5), 434–451) and 1.340 per diagonal step (Vossepoel and Smeulders, 1982,
*Comput. Graph. Image Process.* 20(4), 347–364, Table 3), remove on average the
length overestimate of an 8-connected pixel chain, which a sub-pixel centerline
does not have.

### 2.8 Other centerlines an analysis can be run on

The centerline is chosen per analysis, in GUI01 (`centerline_method` in the
Kinkdetector group) or with `cli.py process --centerline`. All eight methods
keep the skeleton track's decision of which pixels form the fiber and in which
order, and return one point per skeleton-track point, so everything in §1 holds
for each of them. They also share the frame, the climb (§2.3), the reliability
tests, which are taken at the half-maximum level whatever the method
(§2.4–§2.5), the Whittaker join, and the crest height (§2.6). Only where each
point is placed differs:

| `centerline_method` | Label in the comparison | Where each point is placed |
|---|---|---|
| `half_max_025w` (default) | C | Midpoint of the half-maximum crossings; frame and offsets over W/4 (§2.2–§2.5) |
| `half_max_05w` | C at 0.5 W | The same, with frame and offsets over 0.5 W |
| `skeleton_pixels` | A | The skeleton-track pixel itself |
| `smoothed_skeleton_05w` | B | The skeleton track Gaussian-smoothed along its length over 0.5 W |
| `smoothed_skeleton_1w` | B' | The same over 1 W |
| `quarter_max` | D | Midpoint of the crossings at a quarter of the amplitude |
| `centroid` | E | Centroid of the section's height above its base, over the run above 10 % |
| `crest` | F | The crest reached by the climb of §2.3, refined by a parabola |

The smoothing widths and levels are:

```python
# source: afm_nanofiber_analyzer/centerline.py::_SKELETON_SMOOTH_WIDTHS, _WIDE_SMOOTH_WIDTHS, _QUARTER_LEVEL, _CENTROID_LEVEL
_SKELETON_SMOOTH_WIDTHS = {
    SMOOTHED_SKELETON_05W: 0.5,
    SMOOTHED_SKELETON_1W: 1.0,
}
_WIDE_SMOOTH_WIDTHS = 0.5
_QUARTER_LEVEL = 0.25
_CENTROID_LEVEL = 0.10
```

`half_max_05w` differs from the default only in the smoothing of the frame and
of the offsets (the excerpts of §2.2 and §2.5). Methods D, E and F replace the
offset of §2.4 after the reliability tests have been taken:

```python
# source: afm_nanofiber_analyzer/centerline.py::_refine
if method == QUARTER_MAX_CENTERLINE:
    ql, qr, qok = _level_crossings(
        prof, s, left, right, base + _QUARTER_LEVEL * amplitude)
    offset = np.where(qok, 0.5 * (ql + qr), s[k])
    weight = weight * qok
elif method == CENTROID_CENTERLINE:
    cl, cr, cok = _level_crossings(
        prof, s, left, right, base + _CENTROID_LEVEL * amplitude)
    run = window & (s[None, :] >= cl[:, None]) & (s[None, :] <= cr[:, None])
    mass = np.where(run, np.clip(prof - base[:, None], 0.0, None), 0.0)
    total = mass.sum(1)
    has_mass = cok & (total > 0)
    offset = np.where(
        has_mass,
        (mass * s[None, :]).sum(1) / np.where(total > 0, total, 1.0),
        s[k],
    )
    weight = weight * has_mass
elif method == CREST_CENTERLINE:
    d = int(round(1.0 / _WIDTH_STEP_PX))
    pl = prof[rows, np.clip(k - d, 0, ns - 1)]
    pr = prof[rows, np.clip(k + d, 0, ns - 1)]
    curv = pl - 2.0 * peak + pr
    delta = np.where(
        curv < 0, 0.5 * (pl - pr) / np.where(curv != 0, curv, -1.0), 0.0)
    offset = s[k] + np.clip(delta, -1.0, 1.0) * d * _WIDTH_STEP_PX
```

`_level_crossings` finds the two crossings of a level on either side of the
maximum, as §2.4 does at half the amplitude:

```python
# source: afm_nanofiber_analyzer/centerline.py::_level_crossings
n, ns = prof.shape
rows = np.arange(n)
col = np.arange(ns)[None, :]
below = prof < level[:, None]
li = np.where(left & below, col, -1).max(1)
ri = np.where(right & below, col, ns).min(1)
ok = (li >= 0) & (ri < ns)
jl = np.clip(li, 0, ns - 2)
jr = np.clip(ri, 1, ns - 1)
pl0 = prof[rows, jl]
pl1 = prof[rows, jl + 1]
xl = s[jl] + (level - pl0) / np.where(pl1 != pl0, pl1 - pl0, 1.0) * _WIDTH_STEP_PX
pr0 = prof[rows, jr - 1]
pr1 = prof[rows, jr]
xr = s[jr - 1] + (pr0 - level) / np.where(pr0 != pr1, pr0 - pr1, 1.0) * _WIDTH_STEP_PX
return xl, xr, ok
```

With $b$ the base and $a$ the amplitude of §2.4:

- **D** places the point at $\tfrac12 (x_\text{L} + x_\text{R})$ of the
  crossings at $b + a/4$.
- **E** places it at $\sum_j m_j s_j / \sum_j m_j$, with
  $m_j = \max(p_j - b, 0)$, over the samples between the crossings at
  $b + a/10$, so the tail of a neighbouring fiber does not enter the sum.
- **F** fits a parabola through the crest $p_0$ and the samples $p_\pm$ 1 px
  on either side, $\delta = \tfrac12 (p_- - p_+) / (p_- - 2p_0 + p_+)$, and
  places the point at $s_k + \delta \cdot 1\,\text{px}$ with $\delta$ clipped to
  ±1. A section that is not concave there keeps the crest's sample position $s_k$.

For D and E, a section whose lower level does not close within 1.5 W of the
maximum cannot give a position, so it is marked unreliable and interpolated like
any other (§2.5).

Methods A, B and B' do not move the points onto the height at all. The sections
still supply their reliability and crest height, and the centerline is then
replaced by the skeleton track, raw or smoothed along its length:

```python
# source: afm_nanofiber_analyzer/centerline.py::_refine
if method == SKELETON_PIXEL_LINE:
    line_x, line_y = x.copy(), y.copy()
elif method in _SKELETON_SMOOTH_WIDTHS:
    chain_sigma = _SKELETON_SMOOTH_WIDTHS[method] * width / mean_step
    line_x = _smooth_extrapolated(x, chain_sigma)
    line_y = _smooth_extrapolated(y, chain_sigma)
```

For these three methods the `reliable` column (§3.11) therefore reports the
fraction of the fiber whose cross-section located it, not whether the
centerline point was placed on that section. The `skeleton_pixels` centerline is
a pixel chain, so its length (§2.7) and straightness (§3.5) are measured the way
the skeleton track of a format 1.0 bundle is. Kinks are judged by the same rule
on every centerline, at the fiber's own W ([Analysis algorithms](algorithms.md)
§4.3).

Why `half_max_025w` is the default, and what each alternative does worse on
synthetic and real scans, is in [Evaluation on particular data](validation.md)
§4.2–§4.3.
Re-analyzing the same images with another centerline compares the centerlines,
not the specimens: every length, height and kink changes with it. GUI03
therefore names the centerlines of each group whenever one of them is not the
default.

## 3. The fiber table

GUI04's fiber table has these columns:

```python
# source: guis/GUI04_Tracking_fiber.py::App._build_fiber_table
cols = ("#", "length (nm)", "median (nm)", "max (nm)", "p90 (nm)",
        "straightness", "curvature (rad/" + UNIT_MICROMETER + ")",
        "EP count", "Kink count",
        "kink density (1/" + UNIT_MICROMETER + ")",
        "unjudged", "W (nm)", "reliable")
```

All of them except `#`, `EP count`, and `Kink count` are computed by
`afm_nanofiber_analyzer/measure.py`. The same functions are called by the CSV export, by GUI03, and
by `cli.py measure`, so a value checked here is the value those report.

| Column | Source | Blank when |
|---|---|---|
| `#` | Row position in the displayed list | — |
| `length (nm)` | `Fiber.length`, prefixed `≥` when it is a lower bound (§3.2) | — |
| `median (nm)` | `FiberStats.height_median_nm` | no height sample kept (§3.3) |
| `max (nm)` | `FiberStats.height_max_nm` | no height sample kept (§3.3) |
| `p90 (nm)` | `FiberStats.height_p90_nm` | no height sample kept (§3.3) |
| `straightness` | `measure.fiber_straightness` | contour length is 0 |
| `curvature (rad/µm)` | `FiberStats.curvature_rad_per_um` (`measure.fiber_mean_curvature`) | fiber shorter than the 100 nm window |
| `EP count` | `len(Fiber.ep_indices)` | — |
| `Kink count` | `len(Fiber.kink_indices)` | — |
| `kink density (1/µm)` | `measure.fiber_kink_density` | nothing judged |
| `unjudged` | `len(Fiber.unjudged_indices)` | — |
| `W (nm)` | `FiberStats.width_nm` | width not measured, or a format 1.0 bundle (skeleton track) |
| `reliable` | `FiberStats.line_reliable_fraction` | a format 1.0 bundle (skeleton track) |

The table is filled like this:

```python
# source: guis/GUI04_Tracking_fiber.py::App._populate_fiber_table
x_spp = self.current_image.size_per_pixel
y_spp = self.current_image.y_size_per_pixel
fresh = _table_values(
    compute_fiber_stats(
        fibers, x_spp, y_spp,
        frame_shape=np.shape(self.current_image.calibrated_image),
    ),
)
...
self.fiber_tree.insert("", "end", iid=str(i), values=(
    i,
    ("≥ " if lower_bound else "") + f"{f.length:.0f}",
    blank_if_nan(med, "{0:.2f}"),
    blank_if_nan(mx, "{0:.2f}"),
    blank_if_nan(p90, "{0:.2f}"),
    blank_if_nan(straight, "{0:.3f}"),
    blank_if_nan(curv, "{0:.2f}"),
    len(f.ep_indices),
    len(f.kink_indices),
    blank_if_nan(kink_dens, "{0:.2f}"),
    int(unjudged),
    blank_if_nan(width_nm if width_measured else float("nan"),
                 "{0:.1f}"),
    blank_if_nan(reliable, "{0:.2f}"),
))
```

```python
# source: guis/GUI04_Tracking_fiber.py::_table_values
return [
    (s.height_median_nm, s.height_max_nm, s.straightness,
     s.curvature_rad_per_um,
     fiber_kink_density(s),
     s.height_p90_nm, s.width_nm, s.width_measured,
     s.line_reliable_fraction, s.unjudged_count,
     length_is_lower_bound(s))
    for s in stats
]
```

When no filter is active, the values the analysis worker computed are reused.
Otherwise they are recomputed through the same two functions. Either way, the
cells come from `compute_fiber_stats` and `_table_values`.

### 3.1 `#`

The row's position in the list currently shown. Turning connection on or off,
or applying a height filter, renumbers the list. The number is therefore not a
stable identity: exclusions and connections are stored as skeleton pixels
(§1.3), never as this index.

### 3.2 `length (nm)`

`Fiber.length`, the contour length along the fiber's centerline (§2.7), rounded to
the nanometer. For a connected fibril it includes the straight bridges across
each gap (§5.2).

A `≥` in front of the value marks a length that is only a lower bound, because
the fiber continues past what was measured:

```python
# source: guis/GUI04_Tracking_fiber.py::length_is_lower_bound
return bool(stat.touches_frame) or bool(stat.cut_end_count)
```

The two conditions are recorded by `compute_fiber_stats` from the image shape
and the fiber's endpoints:

```python
# source: afm_nanofiber_analyzer/measure.py::compute_fiber_stats
touches_frame=(None if frame_shape is None
               else _reaches_frame(f, frame_shape)),
cut_end_count=_cut_end_count(f),
```

- **The frame.** The fiber's skeleton track reaches the outermost row or column
  of the analysis array, so the fiber runs on outside the scan. The test has no
  margin: a fiber that leaves the scan reaches the very edge, so a margin would
  only add fibers that come close to the edge without leaving the scan. The
  effect of a margin on the bundled scans is in
  [Evaluation on particular data](validation.md) §6.1.

  ```python
  # source: afm_nanofiber_analyzer/measure.py::_reaches_frame
  if frame is None:
      return False
  height, width = frame
  sx, sy = skeleton_track(fiber)
  gx = sx + fiber.data[0]
  gy = sy + fiber.data[1]
  if gx.size == 0:
      return False
  return bool(
      gx.min() <= 0 or gy.min() <= 0
      or gx.max() >= width - 1 or gy.max() >= height - 1
  )
  ```

- **A cut end.** An end of the centerline whose point is not in `ep_indices`,
  the same definition the height statistics use for a cut end (§3.3): the
  skeleton continued into a crossing there, or the height filter cut the fiber
  (§5.3). A fiber that reaches the frame ends at a skeleton endpoint there, so
  the frame is not counted twice.

  ```python
  # source: afm_nanofiber_analyzer/measure.py::_cut_end_count
  n = len(fiber.xtrack)
  if n == 0:
      return 0
  ends = set(int(i) for i in np.asarray(fiber.ep_indices).tolist())
  return len({0, n - 1} - ends)
  ```

A connected fibril carries a cut end only where its outer fragment ended at a
crossing (§5.2). The CSV export writes both conditions (`touches_frame`,
`cut_end_count`) and how many of the fiber's skeleton endpoints lie on the frame
(`frame_end_count`, `_frame_end_count`). GUI03 can leave the fibers that reach
the frame out of its length statistics, optionally weighting the rest by the
Miles-Lantuéjoul correction (`FiberStats.frame_weight`), or estimate the length
distribution by Kaplan–Meier, which counts a fiber with one end of its own as
known to be at least as long as measured
(`measure.kaplan_meier_length_weights`).

### 3.3 Which height samples count

Not every point of `Fiber.height` enters the height statistics.
`measure.height_sample_mask` leaves out three kinds of sample:

```python
# source: afm_nanofiber_analyzer/measure.py::CUT_END_EXCLUSION_WIDTHS, HEIGHT_UPPER_PERCENTILE
CUT_END_EXCLUSION_WIDTHS = 1.0
HEIGHT_UPPER_PERCENTILE = 90.0
```

```python
# source: afm_nanofiber_analyzer/measure.py::height_sample_mask
n = len(fiber.height)
if n == 0:
    return np.zeros(0, dtype=bool)
measured = getattr(fiber, "height_measured", None)
measured = (np.ones(n, dtype=bool) if measured is None
            else np.asarray(measured, dtype=bool))
mask = measured.copy()
width = float(getattr(fiber, "width_px", float("nan")))
if np.isfinite(width) and width > 0.0 and n > 1:
    ends = set(int(i) for i in np.asarray(fiber.ep_indices).tolist())
    arc = polyline_distance(
        fiber.xtrack, fiber.ytrack, 1.0, getattr(fiber, "pixel_aspect", 1.0))
    zone = CUT_END_EXCLUSION_WIDTHS * width
    if 0 not in ends:
        mask &= ~(arc < zone)
    if n - 1 not in ends:
        mask &= ~(arc > arc[-1] - zone)
    bridge = np.flatnonzero(~measured)
    if bridge.size:
        gap = np.abs(arc[:, None] - arc[bridge][None, :]).min(axis=1)
        mask &= gap >= zone
return mask
```

1. **Bridge samples.** A connected fibril's bridge heights were interpolated by
   the connector (§5.2) and are not measurements of the image. They are marked
   with `Fiber.height_measured` = `False`.
2. **The last width at a cut end.** An end whose point is not in `ep_indices` is
   a cut: the skeleton continued into a crossing there. `imp_tools.remove_bp`
   clears only a 3×3 neighbourhood around the branch point, while the other
   fiber's skirt reaches about one width further. The samples within 1 W of such
   an end, measured in arc length along the centerline in X pixels (Y scaled by
   `Fiber.pixel_aspect`, the unit W is in), therefore partly belong to the
   other fiber. A real fiber end keeps its samples.
3. **A width either side of a bridge.** A bridge spans the gap between two
   fragments that the skeleton was cut into at a crossing (§5.2), so the
   samples beside it are next to that crossing for the same reason as at a cut
   end. The samples within 1 W of a bridge point, measured the same way, are
   left out.

A fragment that lies wholly inside these zones keeps no sample: every sample
it has reads the crossing, so none of them is this fiber's height, and its
height cells are blank (§3.4). A fiber without a width (format 1.0, on the skeleton track) has
neither of the two exclusions that W sets.

### 3.4 `median (nm)`, `max (nm)`, `p90 (nm)`

```python
# source: afm_nanofiber_analyzer/measure.py::compute_fiber_stats
for i, f in enumerate(fibers):
    samples = np.asarray(f.height, dtype=float)
    if samples.size:
        samples = samples[height_sample_mask(f)]
    med = float(np.median(samples)) if samples.size else float("nan")
    mx = float(np.max(samples)) if samples.size else float("nan")
    p90 = (float(np.percentile(samples, HEIGHT_UPPER_PERCENTILE))
           if samples.size else float("nan"))
```

These are the median, the maximum, and the 90th percentile of the crest heights
(§2.6) that the mask keeps; with no sample kept, all three are NaN and the
cells are blank. NumPy's default linear interpolation between order
statistics is used. The maximum is an extreme value and moves with a single
noise spike or contamination particle. `p90` summarizes the tall end of the
fiber without depending on one sample.

### 3.5 `straightness`

```python
# source: afm_nanofiber_analyzer/measure.py::fiber_straightness
length = float(fiber.length)
if not (length > 0.0):
    return float("nan")
if y_size_per_pixel is None:
    y_size_per_pixel = x_size_per_pixel
if not is_pixel_chain_line(getattr(fiber, "centerline", SKELETON_TRACK)):
    dx = (float(fiber.xtrack[-1]) - float(fiber.xtrack[0])) * x_size_per_pixel
    dy = (float(fiber.ytrack[-1]) - float(fiber.ytrack[0])) * y_size_per_pixel
    return float(np.hypot(dx, dy) / length)
x0, x1 = int(fiber.xtrack[0]), int(fiber.xtrack[-1])
y0, y1 = int(fiber.ytrack[0]), int(fiber.ytrack[-1])
steps = max(abs(x1 - x0), abs(y1 - y0))
if steps == 0:
    return 0.0
t = np.linspace(0.0, 1.0, steps + 1)
line_x = np.rint(x0 + t * (x1 - x0)).astype(int)
line_y = np.rint(y0 + t * (y1 - y0)).astype(int)
straight = float(imp_tools.convert_track_to_distance(
    line_x, line_y, x_size_per_pixel, y_size_per_pixel,
)[-1])
return float(straight / length)
```

On the centerline, straightness is the Euclidean distance between the first and
last centerline points divided by the contour length:

$$
\text{straightness} = \frac{\sqrt{(\Delta x\,p_x)^2 + (\Delta y\,p_y)^2}}{L}
$$

1.0 is straight and a coiled fiber approaches 0. A straight synthetic fiber
reads 0.9994: only the centerline's own small sideways noise keeps it below 1. The
endpoints are the ends of the traced part, so a fiber cut at a crossing is
described over the part that was traced.

On a connected fibril (§5.2), the contour length includes the straight bridges
drawn across the gaps where no fiber was observed. The fiber's real path across
a gap is at least as long as the straight bridge, so the straightness of a
connected fibril is at least as high as it would be over that real path.

For the skeleton track of an older bundle, and for the `skeleton_pixels`
centerline (§2.8), the numerator is not the Euclidean chord. It is a digitised straight line between the same two pixels, measured
with the same chain-code metric as the contour. That metric reports a straight
pixel chain along a row, a column or a diagonal about 5 % shorter than its
Euclidean chord, and one in a direction between them up to about 2.6 % longer
(at 22.5°), and measuring both
lengths the same way cancels that bias for a straight fiber.

### 3.6 `curvature (rad/µm)`

```python
# source: afm_nanofiber_analyzer/measure.py::DEFAULT_CURVATURE_WINDOW_NM
DEFAULT_CURVATURE_WINDOW_NM = 100.0
```

```python
# source: afm_nanofiber_analyzer/measure.py::fiber_curvature_profile
if y_size_per_pixel is None:
    y_size_per_pixel = x_size_per_pixel
horizon = np.asarray(fiber.horizon, dtype=float)
if horizon.size < 3 or float(horizon[-1]) < window_nm:
    return np.empty(0, dtype=float)
xs = np.asarray(fiber.xtrack, dtype=float) * x_size_per_pixel
ys = np.asarray(fiber.ytrack, dtype=float) * y_size_per_pixel
half = window_nm / 2.0
tolerance = 1e-9 * window_nm
before = np.searchsorted(horizon, horizon - half + tolerance, side="right") - 1
after = np.searchsorted(horizon, horizon + half - tolerance, side="left")
valid = (after < horizon.size) & (before >= 0)
before = np.clip(before, 0, horizon.size - 1)
measured = getattr(fiber, "height_measured", None)
if measured is not None:
    bridged = np.concatenate(([0], np.cumsum(~np.asarray(measured, dtype=bool))))
    last = np.clip(after, 0, horizon.size - 1)
    valid &= bridged[last + 1] == bridged[before]
if not valid.any():
    return np.empty(0, dtype=float)
i = np.nonzero(valid)[0]
j = before[i]
k = after[i]
angle_in = np.arctan2(ys[i] - ys[j], xs[i] - xs[j])
angle_out = np.arctan2(ys[k] - ys[i], xs[k] - xs[i])
turn = np.abs((angle_out - angle_in + np.pi) % (2.0 * np.pi) - np.pi)
arc = (horizon[k] - horizon[j]) / 2.0
good = arc > 0.0
return (turn[good] / arc[good]) * 1000.0
```

```python
# source: afm_nanofiber_analyzer/measure.py::fiber_mean_curvature
profile = fiber_curvature_profile(
    fiber, x_size_per_pixel, y_size_per_pixel, window_nm=window_nm,
)
return float(np.mean(profile)) if profile.size else float("nan")
```

For each centerline point $i$, take $j$, the last point at least half a window
(50 nm of arc) behind it, and $k$, the first point at least half a window ahead.
Two chords are drawn, $j \to i$ and
$i \to k$, and the curvature is the unsigned angle between them divided by half
the arc they span:

$$
\kappa_i = \frac{\lvert \operatorname{wrap}(\phi_{ik} - \phi_{ji}) \rvert}{(s_k - s_j)/2}
\times 1000 \quad [\text{rad/µm}]
$$

The divisor is half the arc because each chord's direction is the tangent at
its own midpoint, so the two directions are only half the window apart. Dividing
by the whole arc reports half the true curvature. The column shows the mean of
$\kappa_i$ over the fiber.

The window is needed even on the sub-pixel centerline. Over a few pixels the
turning angle is set by the centerline's own sideways noise. How closely each
window recovers the curvature of synthetic arcs is in
[Evaluation on particular data](validation.md) §4.22.

A point is used only if at least half a window of arc exists on **both** sides
of it (`before >= 0` and `after < horizon.size`), so the points within 50 nm of
either end have no curvature. The two sides are treated alike because tracing
the fiber the other way swaps the two chords: a window that reached differently
ahead of a point than behind it would give the same fiber another curvature in
the other direction. `tolerance`, a billionth of the window, keeps a point
exactly half a window away inside the window on both sides whatever the
rounding of `horizon`. A fiber shorter than 100 nm has no curvature, and its
cell is blank rather than 0, so it is not read as perfectly straight.

On a connected fibril a point is also left out when its window, from $j$ to $k$,
holds a bridge point (`Fiber.height_measured` is `False`, §5.2). A bridge is a
straight segment drawn across a gap where no fiber was observed, so the turning
at its two ends comes from the connection, not from the fiber. `bridged` counts
the bridge points up to each index, and a window holds none when the count is
the same at both of its ends. A connected fibril every window of which reaches
a bridge has no curvature, and its cell is blank.

The turning angle is unsigned, so a straight fiber does not read 0: the
centerline's own sideways ripple keeps the mean above zero, and image noise
changes it (it raised the mean in all but one of the cases measured); both
depend on the pixel size. How much, on a synthetic straight fiber, is in
[Evaluation on particular data](validation.md) §4.13. GUI03 warns when the
bundles it compares for curvature differ in pixel size.

The column's value is computed once, by `compute_fiber_stats`, at the default
window, and kept with that window in `FiberStats`:

```python
# source: afm_nanofiber_analyzer/measure.py::compute_fiber_stats
curvature_rad_per_um=(
    float("nan") if x_size_per_pixel is None
    else fiber_mean_curvature(
        f, x_size_per_pixel, y_size_per_pixel,
        window_nm=DEFAULT_CURVATURE_WINDOW_NM,
    )
),
curvature_window_nm=DEFAULT_CURVATURE_WINDOW_NM,
```

The CSV export writes both, as `curvature_rad_per_um` (to four decimals) and
`curvature_window_nm`, so a file says which window its curvatures were
measured over. A CSV written before the two columns existed reads with the
curvature undefined.

### 3.7 `EP count`

`len(Fiber.ep_indices)`: the number of the fiber's end points that are
**skeleton endpoints** in the bundle's `ep` array (§1.2). A cut made at a branch
point is not an endpoint, so the count is 2 for a fiber with both ends free, 1
for a fiber cut at one end, and 0 for a fragment between two crossings. For a
connected fibril, each outer end counts only if the fragment it comes from ended
at a skeleton endpoint (§5.2). An endpoint on the image border still counts, even
though the fiber may continue outside the scan.

### 3.8 `Kink count` and `unjudged`

`len(Fiber.kink_indices)` and `len(Fiber.unjudged_indices)`. For a traced
fragment, both are read from the bundle: `kp` holds the judged kinks and `up`
the bends measured within 1.5 W of a centerline end and left unjudged. Both are
matched to the fiber by skeleton pixel (§1.2). The rule that produced them is
[Analysis algorithms](algorithms.md) §4.3–§4.4.

A bend is left unjudged for one of two reasons, recorded per bend in
`Fiber.unjudged_reasons` (`None` for a traced fragment, whose unjudged bends
all lie next to an end): it lies within 1.5 W of an end
(`kink_detector.UNJUDGED_NEAR_END`), or it lies on a connected fibril whose
connection does not judge bridge bends and its window reaches a bridge
(`kink_detector.UNJUDGED_AT_BRIDGE`, §5.2). The `unjudged` column counts both;
the CSV also writes how many were at a bridge (`unjudged_bridge_count`).

A connected fibril or a height-band sub-fiber is a centerline the bundle does
not contain. GUI04 judges it again with `KinkDetector.judge_line`, using the
`kinkangle_deg` recorded in the bundle, so that one image never shows kinks from
two rules (§5.2). An unjudged bend is drawn hollow, as a grey circle next to an
end or a magenta diamond at a bridge (§4.1). It is never counted in
`Kink count`, the kink density, or the CSV kink angles.

### 3.9 `kink density (1/µm)`

```python
# source: afm_nanofiber_analyzer/kink_detector.py::END_MARGIN_WIDTHS
END_MARGIN_WIDTHS = 1.5
```

```python
# source: afm_nanofiber_analyzer/measure.py::fiber_judged_length_um
length_um = float(stat.length_nm) / 1000.0
width_nm = float(getattr(stat, "width_nm", float("nan")))
if np.isfinite(width_nm) and width_nm > 0.0:
    length_um -= 2.0 * END_MARGIN_WIDTHS * width_nm / 1000.0
bridge_nm = float(getattr(stat, "bridge_excluded_nm", 0.0))
if np.isfinite(bridge_nm):
    length_um -= bridge_nm / 1000.0
if length_um <= 1e-9:
    return float("nan")
return length_um
```

```python
# source: afm_nanofiber_analyzer/measure.py::fiber_kink_density
length_um = fiber_judged_length_um(stat)
if not np.isfinite(length_um):
    return float("nan")
return float(stat.kink_count) / length_um
```

$$
\text{kink density} = \frac{N_\text{kink}}{(L - 2 \times 1.5\,W - L_\text{bridge})/1000}
$$

The divisor is the **judged** length, computed by
`measure.fiber_judged_length_um`; GUI03 sums the same length when it pools the
kinks of an image. The kink rule does not judge a bend within
1.5 W of either end, so dividing by the whole contour would bias the density
low, most of all on dense specimens with many short fragments. A fiber shorter
than 3 W had nothing judged and is blank. A fiber with no kink over a judged
length is a real 0.00. The W used here is `FiberStats.width_nm` even when it is
the fallback width, which the `W (nm)` column leaves blank. A fiber without a
width (format 1.0, on the skeleton track) is divided by its whole contour.

$L_\text{bridge}$ is `FiberStats.bridge_excluded_nm`, 0 for a fiber without a
bridge. On a connected fibril of a bundle of format 1.1 or later it is the
length of the bridges inside the judged span: a bridge is a straight segment across a gap where no fiber was observed,
so its only bends are its two corners, where it meets the fragments. With
bridge bends judged, a kink at such a corner is counted while the bridge's
length is still left out. When the connection does not judge bridge bends,
$L_\text{bridge}$ also covers every position whose window (±0.75 W) reaches a
bridge, because no bend there was judged. The kink rule computes it
(`KinkJudgement.bridge_excluded_px`, §5.2) and `compute_fiber_stats` converts
it to nm with the X pixel size. A CSV written before the `bridge_excluded_nm` column existed reads as 0, the
divisor it was written with.

The CSV export writes the density as `kink_density_per_um` (to four decimals),
computed by the same `fiber_kink_density` when the file is written. Reading a
CSV back does not read that column: the density is computed again from the
columns it is made of.

### 3.10 `W (nm)`

```python
# source: afm_nanofiber_analyzer/measure.py::compute_fiber_stats
width_px = float(getattr(f, "width_px", float("nan")))
width_nm = (
    width_px * x_size_per_pixel
    if x_size_per_pixel is not None and np.isfinite(width_px)
    else float("nan")
)
```

The apparent width W of §2.1, converted to nanometers with the **X** pixel size.
W is measured along the normal in X pixels with Y scaled by the pixel aspect
(§2), so for a bundle of format 1.3 or later with a recorded scan size it is
exact whatever the fiber's direction. An older bundle was measured in pixel geometry (§1.2): on a scan
whose X and Y pixel sizes differ its W is exact only for a fiber running along
Y. The pixel aspect comes from the bundle's recorded scan size and the X pixel
size from GUI04's scale field, so the two agree when the scale field holds the
recorded scan size. The cell is blank when the fallback width was substituted
(`Fiber.width_measured` is `False`); the load log reports how many fibers used
it. W is the scale at which the fiber's kinks were judged, and it includes the
probe's broadening. It is not the fiber's physical diameter.

### 3.11 `reliable`

```python
# source: afm_nanofiber_analyzer/measure.py::compute_fiber_stats
reliable = getattr(f, "line_reliable", None)
reliable_fraction = (
    float("nan") if reliable is None or len(reliable) == 0
    else float(np.mean(np.asarray(reliable, dtype=bool)))
)
```

The fraction of centerline points whose position was measured on this fiber's own
cross-section (§2.5) rather than interpolated. On a centerline placed on the
cross-sections (every method but the skeleton-based ones, §2.8), a low value
means much of the centerline follows the smoothed skeleton track rather than
the height, so the kinks and curvature found there have the shape of the
skeleton track. On a skeleton-based centerline every point follows the
skeleton track whatever the value.
A connected fibril counts its bridge points as not reliable (§5.2).

## 4. The fiber detail window

### 4.1 The fiber image

```python
# source: guis/GUI04_Tracking_fiber.py::FiberDetailWindow._redraw_fiber_image
x_scale, y_scale, unit_label = app._get_extent_scale_xy_and_unit()
if app.current_image is not None:
    full_h, full_w = app.current_image.calibrated_image.shape[:2]
    x_spp = x_scale / full_w
    y_spp = y_scale / full_h
...
legend: List = []
if app.show_fiber_track_var.get() and len(fiber.xtrack) > 0:
    tx = (fiber.xtrack + off_x + 0.5) * x_spp
    ty = (fiber.ytrack + off_y + 0.5) * y_spp
    bridge = bridge_point_mask(fiber)
    measured = getattr(fiber, "height_measured", None)
    unobserved = (np.zeros(len(tx), dtype=bool) if measured is None
                  else ~np.asarray(measured, dtype=bool))
    ax.plot(np.where(unobserved, np.nan, tx), np.where(unobserved, np.nan, ty),
            color="lime", lw=1.0, alpha=0.75, zorder=4)
    if bridge.any():
        ax.plot(np.where(bridge, tx, np.nan), np.where(bridge, ty, np.nan),
                color="lime", lw=1.0, alpha=0.9, linestyle=(0, (2, 2)),
                zorder=4, label="Bridge (not observed)")
        legend.append("bridge")
if app.show_fiber_kink_var.get() and len(fiber.kink_indices) > 0:
    kx = (fiber.xtrack[fiber.kink_indices] + off_x + 0.5) * x_spp
    ky = (fiber.ytrack[fiber.kink_indices] + off_y + 0.5) * y_spp
    ax.scatter(kx, ky, c="cyan", s=20, zorder=5, label="Kink")
    legend.append("kink")
near_end, at_bridge = unjudged_split(fiber)
if app.show_fiber_kink_var.get():
    for idx, style, label in (
            (near_end, dict(marker="o", edgecolors="0.6"),
             "Not judged (near end)"),
            (at_bridge, dict(marker="D", edgecolors="magenta"),
             "Not judged (bridge)")):
        if len(idx) == 0:
            continue
        ax.scatter((fiber.xtrack[idx] + off_x + 0.5) * x_spp,
                   (fiber.ytrack[idx] + off_y + 0.5) * y_spp,
                   s=20, facecolors="none", linewidths=1.0, zorder=5,
                   label=label, **style)
        legend.append(label)
if any(item != "kink" for item in legend):
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.01),
              ncol=len(legend), fontsize=max(fs_tick - 2, 6),
              frameon=False, handletextpad=0.4, columnspacing=1.0)
```

The green curve is the centerline (`Fiber.xtrack` / `Fiber.ytrack`), along
which every number in the table is measured. On a connected fibril, the part of
the centerline across each bridge (§5.2) is drawn dashed: it is a straight
segment where no fiber was observed. `bridge_point_mask` marks the bridge
points and the fragment point on either side, so the dashed segment runs from
one fragment to the next. Cyan dots are kinks. Unjudged bends are hollow:
grey circles for those next to an end, magenta diamonds for those at a bridge
when the connection does not judge bridge bends (`unjudged_split` separates
the two by `Fiber.unjudged_reasons`, §3.8). All are drawn at their index on the
centerline. A legend appears above the image when the view shows a bridge or an unjudged bend.
The 0.5 offset puts each coordinate at the center of its pixel, so the
centerline sits on the ridge. The overview draws the same two kinds of
unjudged bend with the same markers.

This view scales the axes by the displayed extent divided by the array size
(`x_scale / full_w`). The measurement pixel size divides by the array size plus
one (see *Conventions*), so the drawn axes and the measured lengths differ by
one pixel in the scan width.

### 4.2 The height profile

```python
# source: guis/GUI04_Tracking_fiber.py::FiberDetailWindow._redraw_profile
horizon = np.asarray(fiber.horizon, dtype=float)
height = np.asarray(fiber.height, dtype=float)
used = height_sample_mask(fiber)
if used.all():
    ax.plot(horizon, height, color="dimgray", lw=1.5)
else:
    grown = used | np.roll(used, 1) | np.roll(used, -1)
    ax.plot(horizon, np.where(grown, height, np.nan),
            color="dimgray", lw=1.5)
    ax.plot(horizon, np.where(~used, height, np.nan),
            color="silver", lw=1.2, linestyle="--")
if app.show_medmax_var.get() and used.any():
    med = float(np.median(height[used]))
    mx  = float(np.max(height[used]))
...
if app.show_kink_var.get() and len(fiber.kink_indices) > 0:
    for i, ki in enumerate(fiber.kink_indices):
        if ki < len(fiber.horizon):
            ax.axvline(x=fiber.horizon[ki], color="cyan", linestyle="--", lw=1.0,
                       label="Kink" if i == 0 else None)
```

The profile plots `Fiber.height` (the crest heights, §2.6) against
`Fiber.horizon` (§2.7). The samples the height statistics use are solid. The ones
`height_sample_mask` leaves out (§3.3) are dashed and lighter. The median and
maximum guide lines are computed from the same mask as `median (nm)` and
`max (nm)`, so the plot and the table always agree; a fiber with no sample kept
has no guide lines, as its cells are blank. The vertical cyan lines mark
the kinks at their distance along the centerline.

## 5. Connected fibrils

GUI01 cuts the skeleton at every crossing and branch, so one physical fibril
reaches GUI04 as several fragments. Pressing 「自動連結」 runs a search that
decides which fragments form one fibril. The connection dialog lists the
candidates for one fiber so that a join can be chosen by hand. Both kinds of
join are saved as chains of fragments and rebuilt at measurement time.

### 5.1 Candidate values

```python
# source: afm_nanofiber_analyzer/fiber_connector.py::ConnectParams
clusters_range: float = 20.0
angle_threshold: float = 110.0
lookback_length: int = 15
num_avg_points: int = 5
height_diff_ratio: float = 1.0
trim_points: int = 5
judge_bridge_kinks: bool = True
```

The search and the candidate list read the **skeleton pixels** (§1.3), in
`(row, col)` order. Which fragments continue each other is a question of
topology, and the thresholds were tuned on the skeleton. Every point the gates
compare is first put into specimen geometry by `_physical`, which multiplies
the row by the pixel aspect (`FiberTrackingImage.pixel_aspect`, §1.2): for a
bundle of format 1.3 or later with a recorded scan size, on a scan whose X and
Y pixel sizes differ, distances (in X pixels) and angles are then the
specimen's, as on the centerline. With square pixels, and for an older bundle
or one without a recorded scan size (aspect 1), nothing changes. For each end $B$ of a
fragment, the look-back point $A$ lies `lookback_length` − 1 = 14 skeleton-track
points inside it. For a fragment shorter than 15 points, it is the fragment's other
end:

```python
# source: afm_nanofiber_analyzer/fiber_connector.py::_fragment_end_geometry
sx, sy = skeleton_track(frag)
xs = sx + frag.data[0]
ys = sy + frag.data[1]
step = min(lookback_length, len(xs))
ends[i, 0] = _physical((ys[0], xs[0]), aspect)
backs[i, 0] = _physical((ys[step - 1], xs[step - 1]), aspect)
ends[i, 1] = _physical((ys[-1], xs[-1]), aspect)
backs[i, 1] = _physical((ys[-step], xs[-step]), aspect)
```

```python
# source: afm_nanofiber_analyzer/fiber_connector.py::_physical
return (float(point[0]) * float(aspect), float(point[1]))
```

Each fragment's height for the height gate is the median of the calibrated
image over its skeleton pixels. This is not the crest height of §2.6.

```python
# source: afm_nanofiber_analyzer/fiber_connector.py::_fragment_median_heights
medians[i] = float(np.median(calibrated[ys, xs]))
```

The dialog searches within twice `clusters_range`, 40 px by default:

```python
# source: afm_nanofiber_analyzer/fiber_connector.py::MANUAL_RANGE_FACTOR
MANUAL_RANGE_FACTOR = 2.0
```

```python
# source: afm_nanofiber_analyzer/fiber_connector.py::_manual_reach
if radius is None:
    return float(params.clusters_range * MANUAL_RANGE_FACTOR)
return float(radius)
```

For every end $C$ of another fiber within that radius, with look-back point
$D$, the dialog reports:

```python
# source: afm_nanofiber_analyzer/fiber_connector.py::_candidates_for
dist = float(np.hypot(B[0] - C[0], B[1] - C[1]))
if dist > reach:
    continue
angle_abd = angle_between_three_points(A, B, D)
angle_acd = angle_between_three_points(A, C, D)
low = min(medians[index], medians[j])
ratio = (
    abs(medians[index] - medians[j]) / low if low > 0 else 0.0
)
auto = (
    dist <= params.clusters_range
    and angle_abd > params.angle_threshold
    and angle_acd > params.angle_threshold
    and ratio <= params.height_diff_ratio
)
out.append({
    "index": j,
    "self_end": e,
    "other_end": f,
    "distance": dist,
    "angle": float(min(angle_abd, angle_acd)),
    "height_ratio": float(ratio),
    "auto": bool(auto),
})
out.sort(key=lambda c: (not c["auto"], c["distance"]))
best: Dict[int, Dict] = {}
for cand in out:
    best.setdefault(cand["index"], cand)
return list(best.values())
```

Every pair of ends within the radius is scored, but the dialog shows **one row
per partner fiber**: the pair that sorts first, with the ones that pass all
gates first and then by distance. A short partner has both of its ends near the
selected fiber, and listing every pair showed the same fiber number up to four
times with different distances and angles. The row's `self_end` and
`other_end` are the ends the manual connection then joins.

Both angles come from `angle_between_three_points`. Its parameters `A`, `B`
and `D` are `(row, col)` points, and it returns the interior angle at the
middle one, `B`, in degrees,
$\theta = \arccos\dfrac{(A-B)\cdot(D-B)}{\lVert A-B\rVert\,\lVert D-B\rVert}$,
with the cosine clipped to $[-1, 1]$; when either side has zero length it
returns 0. The second call passes $C$ as the middle point.

```python
# source: afm_nanofiber_analyzer/fiber_connector.py::angle_between_three_points
ba = np.array(A) - np.array(B)
bd = np.array(D) - np.array(B)
denom = np.linalg.norm(ba) * np.linalg.norm(bd)
if denom == 0:
    return 0.0
cosine_angle = np.dot(ba, bd) / denom
return float(np.degrees(np.arccos(np.clip(cosine_angle, -1.0, 1.0))))
```

| Dialog column | Value |
|---|---|
| distance (px) | $\lVert B - C \rVert$ in X pixels, with the row scaled by the pixel aspect. It is not converted to nm. |
| angle (degree) | $\min(\angle ABD,\ \angle ACD)$. Two fragments that continue in a straight line give about 180°, and a U-turn gives about 0°. |
| height diff | $\lvert m_1 - m_2 \rvert / \min(m_1, m_2)$ for the two median heights; 0 when the lower median is not positive. |
| 自動 | Whether all four gates pass: distance ≤ `clusters_range`, both angles > `angle_threshold`, height diff ≤ `height_diff_ratio`. |

The gates are **reported, not applied**, so a continuation the angle gate
rejects can still be chosen by hand. The list comes back in the order
`_candidates_for` sorted it, the ones that pass all gates first and then by
distance:

```python
# source: afm_nanofiber_analyzer/fiber_connector.py::connection_candidates
ends, backs = _fragment_end_geometry(
    fibers, params.lookback_length, _aspect_of(image))
medians = _fragment_median_heights(image.calibrated_image, fibers)
reach = _manual_reach(params, radius)
return _candidates_for(index, ends, backs, medians, params, reach)
```

### 5.2 Building a fibril from a chain

A chain is an ordered list of fragments, each with a flag saying whether to
reverse it. `connect_selection.resolve_plan_chains` reads it from the saved plan
and turns it, if needed, to run from its lower-numbered fragment to its
higher-numbered one: the kink rule samples the centerline from its first point,
so one fibril stored in the two directions would otherwise be judged twice and
could carry different kink angles. `_build_chain_fiber` joins the fragments end
to end:

```python
# source: afm_nanofiber_analyzer/fiber_connector.py::_build_chain_fiber
long_enough = len(fh) > trim + n_avg
head_trim = trim if (k > 0 and long_enough) else 0
tail_trim = trim if (k < last and long_enough) else 0
...
if xs:
    b_y, b_x = ys[-1], xs[-1]
    c_y, c_x = fy[0], fx[0]
    tail_avg = float(np.mean(hs[-min(n_avg, len(hs)):]))
    head_avg = float(np.mean(fh[:min(n_avg, len(fh))]))
    num_points = max(abs(b_y - c_y), abs(b_x - c_x))
    if num_points > 1:
        bridge_y = np.linspace(b_y, c_y, num=num_points).round().astype(int).tolist()[1:-1]
        bridge_x = np.linspace(b_x, c_x, num=num_points).round().astype(int).tolist()[1:-1]
        ys.extend(bridge_y)
        xs.extend(bridge_x)
        if on_centerline and not pixel_line:
            lys.extend(np.linspace(lys[-1], fly[0], num=num_points).tolist()[1:-1])
            lxs.extend(np.linspace(lxs[-1], flx[0], num=num_points).tolist()[1:-1])
        else:
            lys.extend(bridge_y)
            lxs.extend(bridge_x)
        bridge_h = np.linspace(tail_avg, head_avg, num=num_points).tolist()[1:-1]
        hs.extend(bridge_h)
        rel.extend([False] * len(bridge_h))
        meas.extend([False] * len(bridge_h))
```

1. **Trim.** At each joined end, `trim_points` = 5 points are removed to drop the
   noise of the crossing where the fragment was cut. A fragment is trimmed only
   if it is longer than `trim_points` + `num_avg_points`. If the two trims
   would consume an interior fragment entirely, its tail trim is dropped, and
   then its head trim if that is still not enough.
2. **Bridge.** The gap between the two trimmed ends is filled with
   $\max(\lvert\Delta\text{row}\rvert, \lvert\Delta\text{col}\rvert) - 2$ points
   on a straight segment. This is done on the skeleton track and on the centerline
   together, so the two stay index-aligned. On the `skeleton_pixels` centerline
   the centerline's bridge is the bridge pixels themselves, so the fibril stays a
   pixel chain. Each fragment keeps the centerline
   it was displayed with. Joining does not move it.
3. **Bridge heights.** The bridge heights run linearly from the mean of the last
   `num_avg_points` = 5 heights before the gap to the mean of the first 5 after
   it. Bridge points are marked neither reliable nor measured. They lower the
   `reliable` fraction and are left out of the height statistics, as are the
   samples within a width of them (§3.3), but they count toward `length (nm)`.

The joined centerline then becomes a `Fiber`:

```python
# source: afm_nanofiber_analyzer/fiber_connector.py::_rebuild_connected_fiber
if is_placed_line(kind):
    if is_pixel_chain_line(kind):
        horizon = imp_tools.convert_track_to_distance(
            xtrack, ytrack, size_per_pixel, y_size_per_pixel,
        )
    else:
        horizon = polyline_distance(
            xtrack, ytrack, size_per_pixel, y_size_per_pixel,
        )
...
if is_placed_line(kind):
    aspect = float(getattr(image, "pixel_aspect", 1.0))
    width, width_measured = measure_apparent_width(
        image.calibrated_image, pix_x, pix_y, return_measured=True,
        aspect=aspect,
        peak=getattr(image, "width_peak", WIDTH_PEAK_NEAREST),
        adaptive_range=bool(getattr(image, "width_adaptive", True)),
        symmetric_section=bool(getattr(image, "symmetric_section", True)),
    )
    judged = detector.judge_line(
        line_x, line_y, width, aspect,
        observed=height_measured, judge_bridges=judge_bridges,
    )
    kink_indices, kink_angles = judged.kink_indices, judged.kink_angles
    kink_excess, unjudged_indices = judged.kink_excess, judged.unjudged_indices
    unjudged_reasons = judged.unjudged_reasons
    bridge_excluded_px = judged.bridge_excluded_px
...
ep_indices = np.array([
    i for i, real in zip((0, len(line_x) - 1), end_is_real) if real
], dtype=int)
```

- The fibril's length is the length of the joined centerline, measured as in
  §2.7.
- Its W is measured again (§2.1) over the joined skeleton pixels, bridges
  included.
- Its kinks and unjudged bends are judged again on the joined centerline at that W,
  using the bundle's own `kinkangle_deg` and the pixel aspect its fragments were
  placed with (§1.2). A bend that sat next to a cut end of a fragment is no
  longer next to an end, so it can now be judged.
- The bridges are passed to the kink rule as the points whose height was not
  measured (`observed=height_measured`). Whether a bend whose window reaches a
  bridge is judged is the user's choice, `ConnectParams.judge_bridge_kinks`
  (the checkbox 「継ぎ目の折れもキンクとして判定する」 in the window
  「ファイバー連結の設定」 that GUI04's 「自動連結の設定」 button opens, on by
  default), because a bridge's corners are made by the
  connection, not seen in the image. The setting is saved in the connection
  sidecar. When it is off, such a bend is returned as unjudged with the reason
  `UNJUDGED_AT_BRIDGE` (§3.8), unless it lies within 1.5 W of an end, which
  takes the reason `UNJUDGED_NEAR_END`. On the skeleton track of a format 1.0
  bundle the fibril is judged by the polyline rule and the setting has no
  effect. Either way the rule reports the length the
  bridges take out of the span kinks are counted over (`bridge_excluded_px`),
  which the kink density leaves out of its divisor (§3.9).

```python
# source: afm_nanofiber_analyzer/kink_detector.py::_bridge_intervals
if observed is None:
    return []
unobserved = ~np.asarray(observed, dtype=bool)
if unobserved.size != arc.size or not unobserved.any():
    return []
edges = np.diff(np.concatenate([[0], unobserved.astype(np.int8), [0]]))
starts = np.nonzero(edges == 1)[0]
stops = np.nonzero(edges == -1)[0] - 1
last = arc.size - 1
return [(float(arc[max(a - 1, 0)]), float(arc[min(b + 1, last)]))
        for a, b in zip(starts, stops)]
```

```python
# source: afm_nanofiber_analyzer/kink_detector.py::KinkDetector.judge_line
...
point_arc = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(x), np.diff(y)))])
bridges = _bridge_intervals(observed, point_arc)
...
    if not margin <= p <= length - margin:
        unjudged.append((index, UNJUDGED_NEAR_END))
    elif not judge_bridges and any(
            a <= p + c and b >= p - c for a, b in bridges):
        unjudged.append((index, UNJUDGED_AT_BRIDGE))
...
reach = 0.0 if judge_bridges else c
bridge_excluded = _covered_length(
    [(a - reach, b + reach) for a, b in bridges], margin, length - margin)
```
- Its endpoints are the first and last point, each counted only if the outer
  fragment ended at a skeleton endpoint (§3.7).

### 5.3 The height filter

GUI04's height filter runs after connection. It cuts each fiber into the
contiguous runs whose `Fiber.height` lies in the chosen band, bridge heights
included, and rebuilds each run with `_rebuild_connected_fiber`:

```python
# source: afm_nanofiber_analyzer/fiber_connector.py::filter_fibers_by_height
h = np.asarray(fib.height)
lower_cond = (h >= lower_height) if include_lower_limit else (h > lower_height)
upper_cond = (h <= upper_height) if include_upper_limit else (h < upper_height)
in_band = lower_cond & upper_cond
if not in_band.any():
    continue
...
for start, stop in _contiguous_runs(in_band):
    if stop - start < 2:
        continue
```

A sub-fiber is a piece of its parent's centerline. Its W is re-measured and its kinks
are re-judged on that piece, so its `Kink count`, `unjudged`, `W (nm)`, and
kink density can differ from the parent's. The bridges it keeps are judged as
the parent's were: GUI04 passes the connection's
`ConnectParams.judge_bridge_kinks` to `filter_fibers_by_height`. Its end is a real end only where it
is the parent's own real end. An end made by the filter's cut is a cut, and the
height statistics treat it as one (§3.3).

## 6. Keeping this page current

This page quotes the code. Whenever the quoted code changes, the page has to be
reread. Three mechanisms catch such a change:

- `scripts/check_gui04_docs.py` holds the list of quoted symbols
  (`WATCHED_SYMBOLS`) and runs all the checks: every excerpt matches its symbol,
  every watched symbol is quoted in both languages, the two language versions
  share one heading structure and identical excerpts, every fiber-table column
  has a subsection of §3 whose heading names it, the prose always names
  which of the centerline and the skeleton track it means, and every
  symbol's fingerprint matches
  `tests/gui04_doc_manifest.json`.
- `.githooks/pre-commit` runs it on the staged snapshot and blocks the commit on
  any finding. It also blocks a commit that refreshes the fingerprints without
  touching either language version of this page. `tests/test_gui04_docs.py`
  runs the same checks in CI, where they cannot be skipped.
- The Claude Code hook `.claude/hooks/doc_code_reminder.py` runs after an AI
  agent edits one of the watched files. When the edit changed what a quoted
  symbol computes, it tells the agent which sections to update.

After a change, update the affected sections and excerpts of both
`docs/gui04_measurements.md` and `docs/gui04_measurements.ja.md`, then refresh
the fingerprints:

```text
.venv\Scripts\python.exe scripts\check_gui04_docs.py --update
```

A new column in GUI04's fiber table must be explained in a subsection of §3
of both language versions, with the column name in backticks in its heading
(for example ``### 3.12 `new column` ``). Adding the name to the overview table
alone does not pass the check.

To quote a new symbol, add it to `WATCHED_SYMBOLS` first. The check refuses an
excerpt of a symbol it does not watch, so quoted code is always guarded.
