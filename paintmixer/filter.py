"""
AI Tool Usage Disclaimer: In part, AI-based tools were used to assist during the implementation of this codebase for occasional debugging and questions related to basic syntax and usage of native and third-party functions. AI was used to create boilerplate docstrings from the type hints. All code has been reviewed, and tested line-by-line by the author. The author considers this usage as minor, similar to using search engines and package documentation.

Filter and Gamut Module

For general background consider the references.

References:
    - H. Edelsbrunner, A Short Course in Computational Geometry and Topology, 1st ed. in SpringerBriefs in Applied Sciences and Technology Ser. Cham: Springer International Publishing AG, 2014.
    - SciPy community, “scipy.spatial.ConvexHull.” Accessed: Jul. 29, 2026. [Online]. Available: https://docs.scipy.org/doc/scipy/reference/generated/scipy.spatial.ConvexHull.html
"""
from typing import List, Tuple, Dict# for type hints
from paintmixer.utils import *
from paintmixer.unmix import mix_XYZ
from paintmixer import *
import itertools
from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from scipy.spatial import ConvexHull, HalfspaceIntersection # ConvexHull and HalfspaceIntersection use http://www.qhull.org/
try:
    import alphashape
    """Alphashape uses scipy.spatial.Delaunay to create a mesh of tetrahedrons. SciPy uses the qhull library for that (qhull picks the four points to make the tetrahedrons). Then the circumradius of the four points is calculated (I guess one exists for any four points. hard to belief, cant really picture that...). If the radius R < 1/alpha, this tetrahedron is kept. So if alpha is zero, the acceptable radius is infinite and we simply keep the Delaunay triangulation result, the union of which is the convex hull (as Delaunay is a tessellation of the convex hull). In the code, from the kept tetrahedrons we count how often each face appears; if a surface is shared between two, it is internal. It then uses trimesh to make a 3D object of only the surface faces. 
    
    Reference:
        - K. E. Bellock, “Source code for alphashape.alphashape.” Accessed: Jul. 29, 2026. [Online]. Available: https://alphashape.readthedocs.io/en/stable/_modules/alphashape/alphashape.html
        - H. Edelsbrunner, A Short Course in Computational Geometry and Topology, 1st ed. in SpringerBriefs in Applied Sciences and Technology Ser. Cham: Springer International Publishing AG, 2014.
        - SciPy community, “scipy.spatial.ConvexHull.” Accessed: Jul. 29, 2026. [Online]. Available: https://docs.scipy.org/doc/scipy/reference/generated/scipy.spatial.ConvexHull.html
    """
    import trimesh #new
    HAS_GAMUT_PACKAGES = True
except ImportError:
    HAS_GAMUT_PACKAGES = False
    ImportError_txt = "Missing dependencies. Please install them via: pip install \".[gamut]\""


def get_nonlinear_combinations(num_elements: int, res_steps: int) -> np.ndarray:
    """Generate an array of combinations that represent the mixing ratios of the endmember primary colors. We use a nonlinear step modification because the paint mixing ratios do not result in a linear color coordinate shift, but are usually sensitive to small changes at the extremes. [explain what the function does in detail. citation needed]

    Args:
        num_elements (int): The number of colorants the array should represent.
        res_steps (int): The resolution following combinations are based upon.

    Returns:
        np.ndarray: An array of arrays that represent different mixing ratios of the endmembers.
    """
    results = []
    biased_steps = []
    for k in range(res_steps + 1):
        t = k / res_steps
        biased_t = (1 - np.cos(np.pi * t)) / 2
        biased_steps.append(biased_t)

    # primary combinations
    for idx1, idx2 in itertools.combinations(range(num_elements), 2):
        for t in biased_steps:
            row = [0.0] * num_elements
            row[idx1] = t
            row[idx2] = 1.0 - t
            results.append(row)

    # secondary combinations
    # keep one fixed and vary the other two as in the primary combinations to get additional "paths"
    fixed_values = [0.01, 0.1, 0.25, 0.4]
    if num_elements >= 3:
        for triplet in itertools.combinations(range(num_elements), 3):
            for i in range(3):
                fixed_idx = triplet[i]
                vary1_idx, vary2_idx = [idx for j, idx in enumerate(triplet) if i != j] # indexes to vary along path
                for v_fixed in fixed_values:
                    remaining_weight = 1.0 - v_fixed
                    for t in biased_steps:
                        row = [0.0] * num_elements
                        row[fixed_idx] = v_fixed
                        row[vary1_idx] = t * remaining_weight
                        row[vary2_idx] = (1.0 - t) * remaining_weight
                        results.append(row)
    return results

def voxel_downsample(points: np.ndarray, voxel_size: float) -> np.ndarray:
    """Use voxels to filter points that are too close together, which can easily happen when the masstones are very dark.

    Args:
        points (np.ndarray): The input set of generated points.
        voxel_size (float): The size of the voxel cube to consider for point reduction.

    Returns:
        np.ndarray: Set of points with a minimum distance determined by voxel_size. 
    """
    grid_indices = np.floor(points / voxel_size).astype(int) # quantize coordinates to the nearest grid cell
    # find unique grid cells; return_index gives the first point in each cell
    _, unique_indices = np.unique(grid_indices, axis=0, return_index=True)
    if len(points[unique_indices]) < 4: return points # if we remove too much there is no simplex possible
    return points[unique_indices]

def generate_paintset_points(KS_dict_in: Dict, K_inst: float, illuminant: str) -> np.ndarray:
    """Generate a point cloud from a colorant dataset. As we are looking for the volume, we want the points on the surface of the gamut. We want them as equally spaced as possible, to make the most out of a given number of points.

    Args:
        KS_dict (Dict[str, Dict[str, np.ndarray]]): Colorant characterization dataset with K and S values.
        illuminant (str): Scene illuminant.
        K_inst (int): Measurement geometry, but also can be seen as viewing geometry.

    Returns:
        np.ndarray: Set of points that represent the data.
    """
    result_arrays = get_nonlinear_combinations(len(KS_dict_in.keys()), 20)#larger is 
    print(f"Generated {len(result_arrays)} points for paintset.")
    p2 = [XYZ_to_Lab(mix_XYZ(v, KS_dict_in, illuminant, K_inst), illuminant) for v in result_arrays]
    p2 = voxel_downsample(np.array(p2, dtype=float), voxel_size=5.0) # reduce where many colors are already
    print(f"Downsampled to {len(p2)} points for paintset.")
    return p2

def get_intersection_volume(pts1: np.ndarray, pts2: np.ndarray) -> float:
    """Determine the intersection volume of two convex hulls between two input point clouds. 
    
    The hulls have half-spaces (planes as the faces separating inside and outside) defined by the plane equations in `hull.equations`. We get the interior points and take the mean to get more interior to the intersection volume. The HalfspaceIntersection() algorithm requires those deeply interior points to determine interiority, and the plane equations, to find the intersection volume. Using the equations allows us to find the intersecting point, whereas using the combined internal points would miss those and create a smaller volume. See the reference for visual explaination, or the qhull implementation directly.
    
    Args:
        pts1 (np.ndarray): First cloud.
        pts2 (np.ndarray): Second cloud.

    Returns:
        float: The volume of the intersection in CIELAB units.
    
    References:
        - D. Mount, “CMSC 754: Lecture 6 ”Halfplane Intersection and Point-Line Duality.” Accessed: Jul. 29, 2026. [Online]. Available: https://www.cs.umd.edu/class/spring2020/cmsc754/Lects/lect06-duality.pdf

    """
    def get_interior_pts(points: np.ndarray, hull_eqs: np.ndarray) -> np.ndarray:
        """Find points that are inside both hulls. 
        
        For the plane equation Ax + By + Cz + D we have matrix multiplication (@ operator) between normal vectors (perpendicular to facet) and the points with `points @ hull_eqs[:, :-1].T` and the offset D with `hull_eqs[:, -1]`. Considering a tolerance, the point (row) should be behind np.all planes (columns) for inclusion.

        Args:
            points (np.ndarray): Points of both clouds.
            hull_eqs (np.ndarray): The plane equations of the determined convex hulls

        Returns:
            np.ndarray: Points that intersect each other.
        """
        return points[np.all(points @ hull_eqs[:, :-1].T + hull_eqs[:, -1] <= 1e-8, axis=1)]

    h1 = ConvexHull(pts1, qhull_options='QJ') #quickjiggle for border points
    h2 = ConvexHull(pts2, qhull_options='QJ')
    eqs = np.vstack([h1.equations, h2.equations]) # stack plane equations
    in_1 = get_interior_pts(pts1, h2.equations)
    in_2 = get_interior_pts(pts2, h1.equations)
    combined_internal = np.vstack([in_1, in_2])
    if len(combined_internal) < 4: return 0 # too few points for volume
    feasible_point = np.mean(combined_internal, axis=0)
    hs = HalfspaceIntersection(eqs, feasible_point)
    return ConvexHull(hs.intersections, qhull_options='QJ').volume

def check_containment(points_array: np.ndarray, alpha: float) -> bool | np.bool_:
    """Check if the mesh generated from the input points in a valid trimesh object, is watertight (has no holes), is a single body (no orphans), and contains all points. 

    Args:
        points_array (np.ndarray): Point cloud.
        alpha (float): Alpha value for alphashape generation.

    Raises:
        ImportError: Requires additional packages.

    Returns:
        bool | np.bool_: Returns the containment metric as a bool.
    """
    if not HAS_GAMUT_PACKAGES: raise ImportError(ImportError_txt)
    try:
        mesh = alphashape.alphashape(points_array, alpha)
        if not isinstance(mesh, trimesh.Trimesh) or len(mesh.faces) == 0: return False # wrong type of mesh 
        if not mesh.is_watertight or mesh.body_count != 1: return False # mesh has holes or is split into multiple parts
        mask, dists, inside = points_in_or_near(mesh, points_array, tol=0.01) # points contained?
        return np.all(mask) # are all input points included?
    except Exception: return False

def find_optimal_alpha(points_array: np.ndarray, precision:float=0.001, max_iter:int=20) -> float:
    """Finds the highest alpha value where all points are contained, the mesh is watertight and a single connected object using basic binary search. This function uses binary search because this method is used by the alphashape package by K. E. Bellock, but we had to reimplement it, as it was not working for us.

    Args:
        points_array (np.ndarray): Point cloud.
        precision (float, optional): Precision of result as ending condition. Defaults to 0.001.
        max_iter (int, optional): Ending condition. Defaults to 20.

    Returns:
        float: The optimal alpha, resulting in the valid alphashape with the tightest fit of the data.
    
    References:
        - K. E. Bellock, “Source code for alphashape.optimizealpha.” Accessed: Jul. 29, 2026. [Online]. Available: https://alphashape.readthedocs.io/en/stable/_modules/alphashape/optimizealpha.html#optimizealpha
    """
    low, high = 0, 10 # alpha of 0 is the convex hull
    pts = np.array(points_array)
    pts /= max(1, pts.max()) # normalize bc alphashape works better
    while check_containment(pts, high) and high < 100:
        low = high
        high *= 2 # ensure high bound fails; if not, double it

    # binary search method aiaiaiaiai
    for _ in range(max_iter):
        mid = (low + high) / 2
        if check_containment(pts, mid):
            best_alpha = mid
            low = mid # go tighter
        else:
            high = mid # failed topology constraints (holes)
            
        if (high - low) < precision: break
    return best_alpha

def alphashape_metrics(points_array: np.ndarray, alpha: float) -> tuple[trimesh.Trimesh, float, bool|np.bool_]:
    """Calculate the alphashape from points, its unscaled volume and if all points are contained, the object is watertight and connected, for the given alpha.

    Args:
        points_array (np.ndarray): Point cloud.
        alpha (float): Alpha value for alphashape generation.

    Raises:
        ImportError: Requires additional packages.

    Returns:
        tuple[trimesh.Trimesh, float, bool|np.bool_]: Tuple of the mesh, its volume and containment metric as bool
    """
    if not HAS_GAMUT_PACKAGES: raise ImportError(ImportError_txt)
    pts, s = normalize_points(points_array)
    mesh = alphashape.alphashape(pts, alpha)
    if isinstance(mesh, trimesh.Trimesh): # result is right type
        print(f"Contained?: {(contained := check_containment(pts, alpha))}")
        mesh.vertices *= s
        true_volume = mesh.volume
        print(f"Volume (CIELAB units): {(true_volume := mesh.volume)}")
    else:
        print("Alpha shape returned an unknown geometry type.")
        true_volume = 0
        contained = False
        mesh.vertices *= s
    return mesh, true_volume, contained

def lab_to_srgb(lab: np.ndarray, illuminant: str) -> np.ndarray:
    """Convert L*a*b* values to sRGB.

    Args:
        lab (np.ndarray): List of Lab values
        illuminant (str): Scene illuminant

    Returns:
        np.ndarray: sRGB values.
    
    References:
        - B. J. Lindbloom. “RGB/XYZ Matrices,” [Online]. Available: http://www.brucelindbloom.com/index.html?Eqn_RGB_XYZ_Matrix.html.
        - http://www.brucelindbloom.com/Eqn_XYZ_to_Lab.html
        - B. J. Lindbloom, “Chromatic Adaptation.” [Online]. Available: http://www.brucelindbloom.com/index.html?Eqn_ChromAdapt.html
        - B. J. Lindbloom, “Lab to XYZ.” [Online]. Available: http://www.brucelindbloom.com/index.html?Eqn_Lab_to_XYZ.html
    """
    # Lab to XYZ
    wp = {'D65': (95.047, 100.0, 108.883), 'D50': (96.422, 100.0, 82.521)} #reference whitepoints
    def inv_f(t):
        return np.where(t**3 > (216/24389), t**3, (116 * t - 16) / (24389/27))# if t**3 > (216/24389) then t**3 else (116 * t - 16) / (24389/27)
    def inv_f2(t, lab):
        return np.where(lab[:, 0] > ((216/24389)*(24389/27)), t**3, lab[:, 0]/ (24389/27))
    Xn, Yn, Zn = wp[illuminant]
    fy = (lab[:, 0] + 16) / 116
    fx = (lab[:, 1] / 500) + fy
    fz = fy - (lab[:, 2] / 200)
    xyz = np.stack([Xn * inv_f(fx), Yn * inv_f2(fy, lab), Zn * inv_f(fz)], axis=-1)# Lab to XYZ

    #ChromAdapt and XYZ to sRGB
    if illuminant == 'D50':
        M_Bradford_D50_to_D65 = np.array([[0.9555766, -0.0230393, 0.0631636],
                                            [-0.0282895,  1.0099416, 0.0210077],
                                            [0.0122982, -0.0204830, 1.3299098]])
        xyz = xyz @ M_Bradford_D50_to_D65.T # ChromAdapt (D50 -> D65)
    lintran_D65 = np.array([[3.2404542, -1.5371385, -0.4985314], 
                            [-0.9692660, 1.8760108, 0.0415560], 
                            [0.0556434, -0.2040259, 1.0572252]])
    rgb_lin = np.clip((xyz / 100.0) @ lintran_D65.T, 0, 1)
    srgb = np.where(rgb_lin < 0.0031308, 12.92 * rgb_lin, 1.055 * (rgb_lin**(1/2.4)) - 0.055) # gamma correction
    res = np.round(np.clip(srgb, 0, 1) * 255).astype(int) # scale to 255 and round i imean its just for plotting so inaccurate is fine
    return res

def points_in_or_near(mesh: trimesh.Trimesh, points: np.ndarray, tol: float = 1e-3) -> tuple[bool|np.bool_, tuple[float], bool|np.bool_]:
    """Check if points are inside or close to surface of mesh. 

    Args:
        mesh (trimesh.Trimesh): Reference mesh.
        points (np.ndarray): Points to test.
        tol (float): Tolerance for nearness. Defaults to 1e-3.

    Raises:
        ImportError: Requires additional packages.

    Returns:
        tuple[bool|np.bool_, tuple[float], bool|np.bool_]: Boolean mask, the distance value and if it is inside.
    """
    if not HAS_GAMUT_PACKAGES: raise ImportError(ImportError_txt)
    pts = np.asarray(points)
    inside = mesh.contains(pts)
    _ , dists, _ = trimesh.proximity.closest_point(mesh, pts) # nearest surface unsigned distance
    mask = inside | (dists <= tol)
    return mask, dists, inside

def normalize_points(points_array: np.ndarray) -> tuple[np.ndarray, float]:
    """Normalize points to range [0,1] and return the scale factor.

    Args:
        points_array (np.ndarray): Point cloud to scale.

    Returns:
        tuple[np.ndarray, float]: Scaled points and scale factor.
    """
    pts = np.array(points_array)
    pts = pts / s if (s := pts.max()) > 1 else 1 # := walrus operator (assignment expression) is efficient here
    return pts, s

def plot_alpha_hull_from_points(points_array: np.ndarray, alpha: float):
    """For manual checking of the alphashape result in interactive 3D.

    Args:
        points_array (np.ndarray): Point cloud.
        alpha (float): Alpha value for alphashape generation.

    Raises:
        ImportError: Requires additional packages.
        ValueError: The mesh is not 3D

    Returns:
        _type_: The trimesh scene object.
    """
    if not HAS_GAMUT_PACKAGES: raise ImportError(ImportError_txt)
    pts_sRGB = np.array(lab_to_srgb(p2, illuminant=illuminant))
    pts, s = normalize_points(points_array)
    mesh = alphashape.alphashape(pts, alpha)
    mask, _, _ = points_in_or_near(mesh, pts, tol=(tol := 0.01)) # points contained?
    print(f"Mesh watertight?: {mesh.is_watertight} ; and body count?: {mesh.body_count}")
    print(f"{mask.sum()} of {len(pts)} points are inside or within {tol} units of surface")
    if not isinstance(mesh, trimesh.Trimesh):
        raise ValueError("Not a trimesh.Trimesh?")
    mesh.visual.face_colors = [200, 200, 200, 255]#gray body
    point_spheres = [trimesh.creation.uv_sphere(radius=0.012).apply_translation(p) for p in pts]
    for i, n in enumerate(point_spheres):
        color = pts_sRGB[i]
        if len(color) == 3: color = [*color, 255] # RGBA
        n.visual.face_colors = color 
    pts_spheres = trimesh.util.concatenate(point_spheres)
    scene = trimesh.Scene([mesh, pts_spheres])
    mesh.vertices *= s
    pts *= s
    print(f"Volume (CIELAB units): {mesh.volume}")
    return scene

def generate_alphashape_scaled(points_array: np.ndarray, alpha: float):
    """This function simply generates the alphashape. It needs to be scaled because the package seems to prefer a normalized version of the input point array.

    Args:
        points_array (np.ndarray): Point cloud.
        alpha (float): Alpha value for alphashape generation.

    Raises:
        ImportError: Requires additional packages.

    Returns:
        mesh: A mesh object of vertices and faces and such.
    """
    if not HAS_GAMUT_PACKAGES: raise ImportError(ImportError_txt)
    pts, s = normalize_points(points_array)
    mesh = alphashape.alphashape(pts, alpha)
    mesh.vertices *= s
    return mesh

def calc_alphashape_intersection(pts1: np.ndarray, pts2: np.ndarray, a1: float, a2: float, n_samples: int=40000, repetitions: int=10):
    """Calculate the intersection volume of two alphashapes with a Monte Carlo integration.

    Args:
        pts1 (np.ndarray): First point cloud.
        pts2 (np.ndarray): Second point cloud.
        a1 (float): First alpha.
        a2 (float): Second alpha.
        n_samples (int, optional): Number of iterations for MC. Defaults to 40000.
        repetitions (int, optional): Number of runs to average. Defaults to 10.
    """
    def calc_volumes_mc(pts1: np.ndarray, pts2: np.ndarray, a1: float, a2: float, n_samples: int=40000) -> tuple[float,float,float]:
        """Individual and intersection volumes of two point clouds using Monte Carlo simulation.

        Args:
            pts1 (np.ndarray): First point cloud.
            pts2 (np.ndarray): Second point cloud.
            a1 (float): First alpha.
            a2 (float): Second alpha.
            n_samples (int, optional): Number of iterations for MC. Defaults to 40000.

        Returns:
            tuple[float,float,float]: Individual volumes and intersection volume.
        """
        mesh1 = generate_alphashape_scaled(pts1, a1) #atp already know a1 and a2 make valid objects
        mesh2 = generate_alphashape_scaled(pts2, a2)
        # monte carlo
        inter_min = np.maximum((bounds1 := mesh1.bounds)[0], (bounds2 := mesh2.bounds)[0]) # overlap of the two bounding boxes
        inter_max = np.minimum(bounds1[1], bounds2[1])
        if np.any(inter_max < inter_min): vol_inter = 0 # no overlap
        else: # sample overlapping zone only
            samples = np.random.uniform(inter_min, inter_max, (n_samples, 3))
            hits_int = np.logical_and(mesh1.contains(samples), mesh2.contains(samples))
            inter_box_vol = np.prod(inter_max - inter_min)
            vol_inter = (np.sum(hits_int) / n_samples) * inter_box_vol
        return mesh1.volume, mesh2.volume, vol_inter

    raw_results = []
    print(f"Starting {repetitions} Monte Carlo integration runs of {n_samples} samples each...")
    for i in range(repetitions):
        v1, v2, v3 = calc_volumes_mc(pts1, pts2, a1, a2, n_samples)
        raw_results.append([v1, v2, v3, v3 / v1])
        print(f"Run {i+1} complete.")# takes a while, so some feedback is good

    data = np.array(raw_results)
    print(data)
    means = np.mean(data, axis=0)#mean of columns
    labels = ["Vol1 (CIELAB units)", "Vol2 (CIELAB units)", "Intersection", "Ratio (inter/v1)"]
    if repetitions > 1:
        stds = np.std(data, axis=0, ddof=1)
    else: 
        stds = np.zeros(data.shape[1])
    stderr = stds / np.sqrt(repetitions)
    
    print(f"{'Metric':<20} | {'Mean':<12} | {'Std Error':<12} n={repetitions}")
    for i, label in enumerate(labels): print(f"{label:<20} | {means[i]:<7.5f} | {stderr[i]:<7.5f}")

def plot_alphashape(p1: np.ndarray, p2: np.ndarray, optimal_alpha1: float, optimal_alpha2: float, illuminant: str, save_fig_path: str):
    """Generate a point cloud at the border of the sRGB cube to determine its volume.
    
    Args:
        p1 (np.ndarray): First point cloud.
        p2 (np.ndarray): Second point cloud.
        optimal_alpha1 (float): First alpha.
        optimal_alpha1 (float): Second alpha.
        illuminant (str): The scene illuminant.
        save_fig_path (str): Absolute path to store the plot as image.

    Examples:
        >>> plot_alphashape(p1, p2, optimal_alpha1-0.1, optimal_alpha2, illuminant)# artifact for optimal alpha srgb otherwise
    """
    # generate alphashapes from points
    mesh = generate_alphashape_scaled(p2, optimal_alpha2)
    face_vertices = (vert := mesh.vertices)[mesh.faces]
    mesh2 = generate_alphashape_scaled(p1, optimal_alpha1)
    face_vertices2 = mesh2.vertices[mesh2.faces]

    fig, axs = plt.subplots(1, 3, figsize=(24/2.54, 8/2.54), subplot_kw={"projection": "3d"}, layout="constrained") # the layout config replaces plt.tight_layout()
    v_rgb_norm = lab_to_srgb(mesh.vertices, illuminant=illuminant) / 255.0 # mpl needs them normalized
    view_configs = {axs[0]: (0, 0, 0), axs[1]: (-90, 0, 0), axs[2]: (0, 90, -90)}
    for ax, (elev, azim, roll) in view_configs.items():
        mesh_collection = Poly3DCollection(face_vertices, facecolors='gray', edgecolors='gray', linewidths=0.3, alpha=0.3)
        ax.add_collection3d(mesh_collection)
        ax.scatter(vert[:, 0], vert[:, 1], vert[:, 2], c=v_rgb_norm, s=5, depthshade=True)
        ax.view_init(elev=elev, azim=azim, roll=roll)
        ax.set(xlabel="L", ylabel="a", zlabel="b", xlim=(0, 100), aspect='equal')
    if save_fig_path != None:
        base_path = Path(save_fig_path)
        path1 = base_path.with_name(f"{base_path.stem}_1{base_path.suffix}")
        plt.savefig(path1, bbox_inches='tight', dpi=72)
    plt.show()

    fig, axs = plt.subplots(1, 3, figsize=(24/2.54, 8/2.54), subplot_kw={"projection": "3d"}, layout="constrained")
    view_configs = {axs[0]: (0, 0, 0), axs[1]: (-90, 0, 0), axs[2]: (0, 90, -90)}
    for ax, (elev, azim, roll) in view_configs.items():
        mesh_collection2 = Poly3DCollection(face_vertices2, facecolors='gray', edgecolors='gray', linewidths=0.01, alpha=0.3)#sRGB cube
        mesh_collection = Poly3DCollection(face_vertices, facecolors='black', edgecolors='black', linewidths=0.3, alpha=1)#paintset
        ax.add_collection3d(mesh_collection2)
        ax.add_collection3d(mesh_collection)
        ax.view_init(elev=elev, azim=azim, roll=roll)
        ax.set(xlabel="L", ylabel="a", zlabel="b", xlim=(0, 100), aspect='equal')
    if save_fig_path != None:
        base_path = Path(save_fig_path)
        path1 = base_path.with_name(f"{base_path.stem}_1{base_path.suffix}")
        plt.savefig(path1, bbox_inches='tight', dpi=72)
    plt.show()

def generate_sRGB_points(precision: int, illuminant: str) -> np.ndarray:
    """Generate a point cloud at the border of the sRGB cube to determine its volume.

    Args:
        precision (float): Adjust the step size (smaller is more precise).

    Returns:
        np.ndarray: Array of points in CIELAB space.

    Examples:
        >>> p1 = generate_sRGB_points(precision=25)
    """
    steps = list(range(0, 256, precision)) # generate sRGB color cube
    if steps[-1] != 255: steps.append(255) # to get the corner no matter what
    grid = itertools.product(steps, repeat=3) # full 3D grid
    outline = [point for point in grid if any(coord in (0, 255) for coord in point)] # only keep points where >= 1 dimension is 0 or 255
    p1 = [XYZ_to_Lab(ChromAdapt_XYZ(sRGB_to_XYZ(point), "D65", illuminant), illuminant) for point in outline]
    #p1 = [XYZ_to_Lab(sRGB_to_XYZ(point), illuminant) for point in outline]
    return np.array(p1, dtype=float)

def filter_KS_dict(KS_dict: Dict[str, Dict[str, np.ndarray]], target_hex_list: list[str] | None, illuminant: str, K_inst: int, max_length: int) -> Dict[str, list[Dict[str, np.ndarray]]] | Dict[str, Dict[str, np.ndarray]] | None:
    """Filter the colorant characterization dictionary either by finding the subset with the largest volume of up to max_length colorants, or by providing a list of target values and generating a list of viable combinations for each target.

    Args:
        KS_dict (Dict[str, Dict[str, np.ndarray]]): Input colorant characterization as K and S parameters.
        target_hex_list (list[str] | None): A list of target HEX values or None (if you want to find the volumes).
        illuminant (str): Scene illuminant.
        K_inst (int): Measurement geometry; useful to adjust viewing condition/gloss.
        max_length (int): Maximum number of colorant we are looking for.

    Returns:
        Dict[str, list[Dict[str, np.ndarray]]] | Dict[str, Dict[str, np.ndarray]] | None: Some type of filtered dictionary.
    """
    def convexhull_volume(KS_dict_in: Dict[str, Dict[str, np.ndarray]], illuminant: str, K_inst: int, target_LAB: list[tuple] | None, coordinate_tracker: Dict[str, List[Dict]], target_hex_list: list[str] | None) -> float:
        """Calculate the convex hull for the colorant combination and find target values that are inside the convex hull. We assume that a coordinate that is contained in the color combination's gamut is mixable with those primaries. 

        Args:
            KS_dict_in (Dict[str, Dict[str, np.ndarray]]): Input colorant characterization as K and S parameters.
            illuminant (str): Scene illuminant.
            K_inst (int): Measurement geometry; useful to adjust viewing condition/gloss.
            target_LAB (list[tuple] | None): Targets to look for.
            coordinate_tracker (Dict[str, List[Dict]]): Dictionary of dictionaries for a given target representing viable mixtures.
            target_hex_list (list[str] | None): List of targets in HEX format.

        Returns:
            float: returns volume metric and information about location 
        """
        def calculate_hull_metrics(hull, points: np.ndarray) -> np.ndarray:
            """Calculate the signed distance (depth) of points relative to the convex hull. This function uses the hyperplane equations of the hull to determine how far "inside" each point is.

            Args:
                hull (scipy.spatial.ConvexHull): convex hull object containing the linear equations for each facet.
                points (np.ndarray): An array of points to check, where N is the number of points and D is the dimensionality.

            Returns:
                np.ndarray: list of depths for each target.
            """
            pts_augmented = np.c_[points, np.ones(len(points))].T
            distances = hull.equations @ pts_augmented
            inside_depths = -np.max(distances[:], axis=0)
            return inside_depths

        start_time_full = time.perf_counter()
        lab_set = generate_paintset_points(KS_dict_in, K_inst, illuminant)
        hull = ConvexHull(lab_set, qhull_options='QJ')
        end_time_full = time.perf_counter()
        wall_time_elapsed = end_time_full - start_time_full
        if target_LAB is not None and target_hex_list is not None:
            targets = np.array(target_LAB)
            is_inside = np.all(hull.equations @ np.c_[targets, np.ones(len(targets))].T <= 1e-12, axis=0) # is_inside is an array of bools for each point in targets
            print(f"Primaries: {len(KS_dict_in.keys())}; Keys: {KS_dict_in.keys()} ;is_inside: {is_inside}")
            inside_depths = calculate_hull_metrics(hull, targets)
            print(f"inside_depths: {inside_depths}")
            for i, inside in enumerate(is_inside):
                if inside or inside_depths[i] > -1:# cielab units outside (negative value) is also fine
                    coord_key = target_hex_list[i]
                    coordinate_tracker[coord_key].append(KS_dict_in)
            return 0, wall_time_elapsed
        else: # no targets, just report volume for combination to find the largest
            print(f"Primaries: {KS_dict_in.keys()}")
            return hull, 0

    all_results = []
    time_hull_construction = 0
    coordinate_tracker = {}
    k_hulls = []
    if target_hex_list is not None:
        target_LAB = []
        for i, element in enumerate(target_hex_list):
            target_LAB.append(XYZ_to_Lab(ChromAdapt_XYZ(sRGB_to_XYZ(HEX_to_sRGB(element)), "D65", illuminant), illuminant))
            coordinate_tracker[target_hex_list[i]] = []
    else: target_LAB = None

    for r in range(2, max_length + 1):
        for combo in itertools.combinations(KS_dict.keys(), r):
            temp_dict = {k: KS_dict[k] for k in combo}
            score, hull_time = convexhull_volume(temp_dict, illuminant, K_inst, target_LAB, coordinate_tracker, target_hex_list)#score is min distance
            #result = score.volume
            result = score.volume if score != 0 else score 
            k_hulls.append(score)
            all_results.append({'keys': combo, 'result': result})
            time_hull_construction += hull_time

    if target_hex_list is not None: # find best gamut
        for coord, matching_dicts in coordinate_tracker.items(): # just reporting for clarity
            print(f"Target {coord} was found inside {len(matching_dicts)} mixtures.")
        if any(not v for v in coordinate_tracker.values()): # if there is no match, calc the best shot for the input colorants
            for k, v in coordinate_tracker.items():
                if not v: coordinate_tracker[k] = [KS_dict.copy()] # i guess i should have used copy a long time ago; needs to be a list obvi
        return coordinate_tracker, time_hull_construction
    else:
        best_by_length = {}
        for item in all_results:
            k_len = len(item['keys'])
            score = item['result']
            if k_len not in best_by_length or score > best_by_length[k_len]['result']:
                best_by_length[k_len] = item # update best for that length 

        # how large is the union of the hulls compared to the entire set? aka how many paints do i need
        def in_hull(points, hull):
            return np.all(np.dot(points, hull.equations[:, :-1].T) + hull.equations[:, -1] <= 1e-12, axis=1)
        master_hull, hull_time = convexhull_volume(KS_dict, illuminant, K_inst, target_LAB, coordinate_tracker, target_hex_list)
        time_hull_construction += hull_time
        bbox_min = master_hull.points[master_hull.vertices].min(axis=0)
        bbox_max = master_hull.points[master_hull.vertices].max(axis=0)

        N = 1000000
        random_points = np.random.uniform(bbox_min, bbox_max, size=(N, 3))
        inside_master_mask = in_hull(random_points, master_hull)
        master_points = random_points[inside_master_mask]
        total_master_count = len(master_points)
        is_covered_by_any_k = np.zeros(total_master_count, dtype=bool)
        for hull in k_hulls:
            inside_this_hull = in_hull(master_points, hull)
            is_covered_by_any_k = is_covered_by_any_k | inside_this_hull

        uncovered_count = np.sum(~is_covered_by_any_k)
        missing_percentage = (uncovered_count / total_master_count) * 100
        coverage_percentage = 100 - missing_percentage # Carathéodory's Theorem means that at k=4, we have 100pct coverage
        print(f"Total points inside master landscape: {total_master_count}")
        print(f"The k-member subsets cover {coverage_percentage:.2f}% of the total landscape.")
        print(f"The higher-order exclusive landscape covers {missing_percentage:.2f}%.")

        if best_by_length: 
            print(f"Colorant combinations with largest gamuts: {(final_list := list(best_by_length.values()))}")
            column_names = final_list[-1]['keys']#get highest optimal combination
            dict_filtered = {k: KS_dict[k] for k in column_names if k in KS_dict}
            return dict_filtered, time_hull_construction
        else: return None, time_hull_construction # No usable combination found.

def filter_KS_dict_alpha(KS_dict: Dict[str, Dict[str, np.ndarray]], illuminant: str, K_inst: int, max_length: int) -> None:
    """This function checks how much color space is covered by the union of all combinations of up to k colorants out of n.

    Args:
        KS_dict (Dict[str, Dict[str, np.ndarray]]): Full input colorants characterization dictionary.
        illuminant (str): Scene illuminant.
        K_inst (int): Measurement geometry
        max_length (int): The number of colorants out of n to sum up their volumes as union.
    
    Examples:
        >>> KS_dict = load_KS_dict(dict_path='Winsor_and_Newton_Professional_Acrylics_KS_dict.pkl')
        >>> filter_KS_dict_alpha(KS_dict=KS_dict, illuminant="D65", K_inst=1, max_length=4)
    """
    k_hulls = []
    for r in range(2, max_length + 1):
        for combo in itertools.combinations(KS_dict.keys(), r):
            temp_dict = {k: KS_dict[k] for k in combo}
            p2 = generate_paintset_points(temp_dict, K_inst, illuminant)
            optimal_alpha_paint = find_optimal_alpha(p2)
            print(f"{str(temp_dict.keys())} --- {optimal_alpha_paint}")
            mesh1 = generate_alphashape_scaled(p2, optimal_alpha_paint)
            k_hulls.append(mesh1)

    # how large is the union of the hulls compared to the entire set? aka how many paints do i need    
    print("Generating Master Alpha Shape...")
    p2 = generate_paintset_points(KS_dict, K_inst, illuminant)
    optimal_alpha = find_optimal_alpha(p2)
    master_alpha = generate_alphashape_scaled(p2, optimal_alpha)
    master_mesh = trimesh.Trimesh(vertices=master_alpha.vertices, faces=master_alpha.faces)
    bbox_min = master_mesh.bounds[0]
    bbox_max = master_mesh.bounds[1]  

    raw_results = []
    repetitions = 10
    n_samples = 10000
    print(f"Starting {repetitions} Monte Carlo integration runs...")
    for i1 in range(repetitions):
        random_points = np.random.uniform(bbox_min, bbox_max, size=(n_samples, 3))
        # Keep only randompoints inside the Master Mesh
        print("Evaluating Monte Carlo points...")
        inside_master_mask = master_mesh.contains(random_points)
        master_points = random_points[inside_master_mask]
        total_master_count = len(master_points)
        covered_by_any = np.zeros(total_master_count, dtype=bool)
        for i, mesh in enumerate(k_hulls):
            inside_mesh = mesh.contains(master_points)# Check which master points fall inside this specific shape
            covered_by_any = covered_by_any | inside_mesh

        uncovered_count = np.sum(~covered_by_any)
        missing_percentage = (uncovered_count / total_master_count) * 100 if total_master_count > 0 else 0
        coverage_percentage = 100 - missing_percentage
        raw_results.append([total_master_count, coverage_percentage, missing_percentage])
        print(f"Run {i1+1} complete.")# takes a while, so some feedback is good

    data = np.array(raw_results)
    means = np.mean(data, axis=0)#mean of columns
    stds = np.std(data, axis=0, ddof=1)
    stderr = stds / np.sqrt(repetitions)
    labels = ["Total points inside master landscape", "The k-member subsets cover", "The higher-order exclusive landscape covers"]
    print(f"{'Metric':<40} | {'Mean':<12} | {'Std Error'}")
    for i, label in enumerate(labels): print(f"{label:<40} | {means[i]:<7.5f} | {stderr[i]:<7.5f}")
    print(f"Total integration points: {repetitions*n_samples} across {repetitions} repetitions.")