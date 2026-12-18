#!/usr/bin/env python3
# proposer — class-free object candidates from one depth image
# Author: Pito Salas and Claude Code
# Version: 2
# Created: 2026-12-18
# Updated: 2026-12-18
# Open Source Under MIT license
"""The geometric proposer of F38: what stands on the floor, with no classes.

Pure numpy and scipy, no ROS. One depth image in, a list of candidates out.
It knows nothing about cans or cups: a candidate is anything compact that
rises from the floor.

How it works
------------
0. Depth pixels on the border between a near thing and a far one are
   dropped (`drop_depth_steps`): they hang in the air between the two.
1. Every depth pixel becomes a 3D point in the robot's `base_footprint`
   frame (x ahead, y left, z up, floor at z = 0).
2. Points between `min_height_m` and `max_height_m` above the floor, within
   the range band, are kept: the rest is floor, ceiling or too far to trust.
3. The kept points are dropped onto a top-down grid. Cells with enough points
   are joined into clusters when they touch, diagonals included.
4. A cluster is a candidate when its largest dimension is inside the size
   band, its lowest point is within `max_base_height_m` of the floor, and
   none of its pixels lie on the right or top edge of the image, or in the
   wider band of poor depth down its left side. A cluster on an edge is
   only partly in view, such as a wall, so its size is not known. A cluster that does not reach the floor is a piece of
   something else: a shelf, the seat of a chair, or noise in far depth.

Why a top-down grid
-------------------
Seen from above, two things that stand apart on the floor are apart, even
when one is in front of the other in the image. Clustering in the image
would join a can to the wall behind it.

What it cannot see
------------------
Anything lower than `min_height_m` (a pen, a cable, a sheet of paper), and
anything the stereo depth has no reading for (very dark, shiny or plain
surfaces). Those are the learned proposer's job, later.

Frames and units
----------------
Everything is in metres and in the robot's frame at the moment of the image.
Moving a candidate into the `map` frame is the caller's job, since only the
caller knows where the robot was.
"""

from dataclasses import dataclass

import numpy as np
from scipy import ndimage


@dataclass(frozen=True)
class ProposerTuning:
    """Every number the proposer depends on. Starting guesses, to be tuned.

    They came from the design note (section 8) and one recording, `disc1`.
    """

    # Points lower than this are floor. The floor itself reads within 6 mm of
    # zero out to 1 m, but carpet and far depth are rougher, hence 4 cm.
    min_height_m: float = 0.04
    # Points higher than this are ignored: nothing on the floor that the
    # low camera can see whole is taller.
    max_height_m: float = 1.0
    # Nearer than this the object is mostly below the image.
    min_range_m: float = 0.3
    # Beyond this the stereo depth is speckled and furniture breaks into
    # fragments.
    max_range_m: float = 2.0
    # A cluster whose lowest point is above this does not stand on the floor.
    max_base_height_m: float = 0.10
    # Side of one cell of the top-down grid. About the depth error at 2 m.
    cell_m: float = 0.03
    # A cell with fewer points than this is treated as empty: stray points
    # between an object and what is behind it would otherwise join the two.
    min_cell_points: int = 3
    # A cluster with fewer points than this is noise.
    min_points: int = 40
    # The size band: the largest dimension of an object, from the design.
    min_size_m: float = 0.05
    max_size_m: float = 1.5
    # A cluster with a pixel this close to the left, right or top edge of the
    # image is cut off by the edge.
    edge_margin_px: int = 3
    # The left side of the depth image is poor for much further in: the two
    # lenses do not both see it. On `disc1`, of 640 columns, the first 20
    # have a reading in a quarter of their pixels and the first 60 in under
    # two thirds, against over four fifths in the middle. A cluster that
    # reaches into this band is dropped like one cut by the edge.
    left_margin_px: int = 60
    # A pixel whose 3x3 neighbourhood spans more depth than this lies on the
    # border between a near thing and a far one, and is dropped. 0 turns the
    # filter off. 0.05 was the best of 0.03, 0.05 and 0.10 on `disc1`.
    max_depth_step_m: float = 0.05


@dataclass(frozen=True)
class Candidate:
    """One proposed object, in the robot's frame at the time of the image.

    Only the side facing the camera is seen, so `depth_m` is usually too
    small and the centre is nearer the robot than the object's true centre,
    by up to half the object's depth.
    """

    # Centre of the cluster's bounding box on the floor: ahead, and left.
    x_m: float
    y_m: float
    # Distance from the robot's centre to that point, along the floor.
    range_m: float
    # Extent across the view (along y) and along it (along x).
    width_m: float
    depth_m: float
    # Height of the highest point above the floor.
    height_m: float
    # Number of depth pixels in the cluster: large when near, small when far.
    point_count: int

    @property
    def size_m(self) -> float:
        """The largest of the three dimensions: what the size band tests."""
        return max(self.width_m, self.depth_m, self.height_m)


def drop_depth_steps(depth_mm: np.ndarray, max_step_m: float) -> np.ndarray:
    """A copy of the depth image without the pixels on depth borders.

    In:
      depth_mm    (rows, cols) uint16 depth image: distance along the lens
                  axis in millimetres, 0 where the camera has no reading.
      max_step_m  the largest spread of depth, in metres, allowed among a
                  pixel and its 8 neighbours. A pixel whose neighbourhood
                  spans more is dropped. Smaller removes more: 0.05 drops
                  the rim of anything standing 5 cm or more in front of
                  what is behind it.
    Out: a new image of the same shape, with the dropped pixels set to 0.
    The input is not changed.

    Stereo depth does not jump cleanly from a near thing to the thing behind
    it: along the border it reports depths in between, points that hang in
    the air. Seen from above they bridge the gap, so a can 10 cm in front of
    a wall becomes one cluster with the wall. Those pixels are the ones whose
    neighbours disagree most about depth.
    """
    # A missing neighbour must not count as "very near": give it the pixel's
    # own largest possible value for the minimum, and leave 0 for the maximum.
    filled = np.where(depth_mm == 0, np.iinfo(np.uint16).max, depth_mm)
    nearest_mm = ndimage.minimum_filter(filled, size=3)
    farthest_mm = ndimage.maximum_filter(depth_mm, size=3)
    spread_mm = farthest_mm.astype(np.int32) - nearest_mm.astype(np.int32)
    return np.where(spread_mm > max_step_m * 1000.0, 0, depth_mm)


def depth_to_points(depth_mm: np.ndarray, intrinsics, camera_in_base: np.ndarray):
    """Points in the base frame for every pixel with a reading.

    In:
      depth_mm        (rows, cols) uint16, distance along the lens axis in
                      millimetres; 0 means no reading.
      intrinsics      any object with `fx_px`, `fy_px` (focal length in
                      pixels) and `cx_px`, `cy_px` (the pixel where the lens
                      axis meets the image). They must be for this image's
                      size: the 640x360 image has fx 457.7, the 160x90 one
                      114.4. `bag_reader.Intrinsics` is such an object.
      camera_in_base  4x4 matrix: the pose of the camera's optical frame
                      (z ahead, x right, y down) in the robot's
                      `base_footprint` frame (x ahead, y left, z up, origin
                      on the floor under the robot's centre). It carries the
                      lens height and the camera's pitch, so the floor comes
                      out at z = 0. Fixed for a given robot; read from
                      `/tf_static`.
    Out:
      points          (N, 3) metres in the robot's frame.
      rows, cols      (N,) the pixel each point came from, so a caller can
                      tell which points lie on the image's edge.
    """
    # Pixels with no reading are dropped here, once, for everything after.
    rows, cols = np.nonzero(depth_mm)
    z_m = depth_mm[rows, cols].astype(np.float64) / 1000.0
    # The pinhole model, inverted: a pixel and its depth give a point in the
    # camera's frame.
    x_m = (cols - intrinsics.cx_px) * z_m / intrinsics.fx_px
    y_m = (rows - intrinsics.cy_px) * z_m / intrinsics.fy_px
    in_camera = np.stack([x_m, y_m, z_m], axis=1)
    # Rotate and shift into the robot's frame. Points are rows, so the
    # rotation is applied transposed.
    points = in_camera @ camera_in_base[:3, :3].T + camera_in_base[:3, 3]
    return points, rows, cols


def propose(
    depth_mm: np.ndarray,
    intrinsics,
    camera_in_base: np.ndarray,
    tuning: ProposerTuning,
) -> list[Candidate]:
    """Candidates in the base frame, from one depth image.

    In:
      depth_mm        (rows, cols) uint16 depth image in millimetres, 0 where
                      there is no reading. Not changed.
      intrinsics      focal length and centre of that image, in pixels; see
                      `depth_to_points`.
      camera_in_base  4x4 pose of the camera in the robot's frame; see
                      `depth_to_points`.
      tuning          every threshold used below; each field is explained in
                      `ProposerTuning`.
    Out: a list of `Candidate`, possibly empty, in no particular order.
    Positions are in the robot's frame at the moment of this image.

    A cluster is dropped, in this order, when it has too few points, touches
    the image's edge, does not reach the floor, or is outside the size band.
    """
    if tuning.max_depth_step_m:
        depth_mm = drop_depth_steps(depth_mm, tuning.max_depth_step_m)
    points, rows, cols = depth_to_points(depth_mm, intrinsics, camera_in_base)
    # Range is measured along the floor from the robot's centre, not from
    # the lens, so that it means the same as a distance on the map.
    range_m = np.hypot(points[:, 0], points[:, 1])
    kept = (
        (points[:, 2] >= tuning.min_height_m)
        & (points[:, 2] <= tuning.max_height_m)
        & (range_m >= tuning.min_range_m)
        & (range_m <= tuning.max_range_m)
    )
    points, rows, cols = points[kept], rows[kept], cols[kept]
    if len(points) == 0:
        return []
    labels = cluster_labels(points, tuning)
    # The bottom edge is not tested: an object near the robot is cut by it
    # and is still worth proposing.
    on_edge = (
        (cols < tuning.left_margin_px)
        | (cols >= depth_mm.shape[1] - tuning.edge_margin_px)
        | (rows < tuning.edge_margin_px)
    )
    candidates = []
    for label in range(1, labels.max() + 1):
        members = labels == label
        if members.sum() < tuning.min_points or on_edge[members].any():
            continue
        if points[members, 2].min() > tuning.max_base_height_m:
            continue
        candidate = describe(points[members])
        if tuning.min_size_m <= candidate.size_m <= tuning.max_size_m:
            candidates.append(candidate)
    return candidates


def cluster_labels(points: np.ndarray, tuning: ProposerTuning) -> np.ndarray:
    """A cluster number per point (0 = none), from a top-down grid.

    In:
      points  (N, 3) points in the robot's frame, already cut to the height
              and range band. Only x and y are used: height plays no part in
              deciding what belongs together.
      tuning  only `cell_m` (the side of a grid cell) and `min_cell_points`
              (how many points make a cell count) are read.
    Out: (N,) integers. Points with the same number above 0 are one cluster;
    0 marks a point whose cell had too few points to count.
    """
    # Which cell each point falls in, shifted so the indices start at 0.
    cells = np.floor(points[:, :2] / tuning.cell_m).astype(np.int64)
    cells -= cells.min(axis=0)
    # How many points landed in each cell. np.add.at counts repeats, which
    # plain indexing would not.
    counts = np.zeros(cells.max(axis=0) + 1, dtype=np.int32)
    np.add.at(counts, (cells[:, 0], cells[:, 1]), 1)
    # Join occupied cells that touch; the 3x3 block of ones makes diagonal
    # neighbours count as touching.
    grid_labels, _ = ndimage.label(
        counts >= tuning.min_cell_points, structure=np.ones((3, 3))
    )
    # Hand each point the number of the cell it is in.
    return grid_labels[cells[:, 0], cells[:, 1]]


def describe(points: np.ndarray) -> Candidate:
    """Measure one cluster.

    In: (N, 3) points of a single cluster, in the robot's frame, in metres.
    N must be at least 1. Their z is height above the floor.
    Out: a `Candidate` with the box around them: its centre on the floor,
    its width, depth and height.
    """
    low, high = points.min(axis=0), points.max(axis=0)
    # The centre of the box, not the mean of the points: the mean is pulled
    # toward wherever the surface happened to be sampled most densely.
    centre_x_m = (low[0] + high[0]) / 2
    centre_y_m = (low[1] + high[1]) / 2
    return Candidate(
        x_m=centre_x_m,
        y_m=centre_y_m,
        range_m=float(np.hypot(centre_x_m, centre_y_m)),
        width_m=high[1] - low[1],
        depth_m=high[0] - low[0],
        # Height is measured from the floor, not from the cluster's lowest
        # point, since the lowest few centimetres are cut off as floor.
        height_m=high[2],
        point_count=len(points),
    )
