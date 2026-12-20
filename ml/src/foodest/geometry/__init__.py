"""M4 Geometry: depth map -> point cloud -> support plane -> aligned coordinates.

Status: modified (idea) + own
Source: AlexGraikos/food_volume_estimation (MIT, (c) 2019 Alexandros Graikos), commit 3b74d9e:
  - depth_estimation/project.py:get_cloud          -> backproject()      (rewritten in numpy, no TF1/K.eval)
  - point_cloud_utils.py:sor_filter                  -> sor_filter()       (same idea, k is fixed instead of a ratio of all points -> O(N k) not O(N^2))
  - point_cloud_utils.py:align_plane_with_axis       -> align_to_plane()   (rewritten with Rodrigues, no scipy.Rotation.as_dcm)
Changes vs. original:
  - support plane is fitted with RANSAC on the points AROUND the food (table/plate ring),
    not with PCA on the food points themselves + "relaxation" shift as in the original;
  - plane normal is oriented towards the camera so heights of food are positive.
"""
from .pointcloud import backproject, sor_filter
from .plane import Plane, fit_plane_ransac, support_ring_mask, align_to_plane
from .container import Container, Rim, build_container, fit_table_plane, measure_rim

__all__ = ["backproject", "sor_filter", "Plane", "fit_plane_ransac", "support_ring_mask", "align_to_plane",
           "Container", "Rim", "build_container", "fit_table_plane", "measure_rim"]
