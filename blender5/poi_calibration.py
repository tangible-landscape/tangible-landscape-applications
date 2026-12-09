import os
import numpy as np
import grass.script as gs
import grass.script.array as garray

"""
Calibration methods for the POI detection procedure
Includes both a depth-only convolution (calibrate_depth)
and a color+depth convolution (calibrate_color_and_depth)
"""


def _resolve_output(output: str) -> str:
    """
    Places relative output paths in the current GRASS mapset directory
    (GISDBASE/LOCATION_NAME/MAPSET). Absolute paths are returned unchanged.
    """
    if os.path.isabs(output):
        return output
    env = gs.gisenv()
    return os.path.join(env["GISDBASE"], env["LOCATION_NAME"], env["MAPSET"], output)


def calibrate_depth(depth: str, labels: str, output: str, dimension: int = 21):
    """
    Generates a filer file based on the depth raster, labelled cork positions, and the square matrix dimension 
    
    :depth The depth raster to use for calculating the ideal kernel
    :labels Binary raster where 1 values are the centers of corks
    :output Path to write the filter file to (relative paths go in the current mapset directory)
    :dimension Dimension of the kernel in raster pixels
    """

    output = _resolve_output(output)
    dimension += ((dimension - 1) % 2)  # Ensuring dimension is odd
    depth_array = np.array(garray.array(depth.replace("/", "\\")), dtype=np.float64)
    label_array = np.array(garray.array(labels.replace("/", "\\"), null=0), dtype=np.int64)

    n, m = depth_array.shape
    assert (n, m) == label_array.shape

    kernel = np.zeros((dimension, dimension), dtype=np.float32)

    window_count = 0
    k = dimension // 2
    for i in range(n):
        for j in range(m):
            if label_array[i][j]:
                if k <= i < n - k and k <= j < m - k:
                    window = depth_array[(i - k):(i + k + 1), (j - k):(j + k + 1)]
                    window = (window - np.nanmin(window)) # / (np.nanmax(window) - np.nanmin(window))
                    kernel += window
                    window_count += 1
    
    kernel /= window_count
    kernel -= np.mean(kernel)  # Extremely important to have a zero-sum kernel

    with open(output, "w") as f:
        f.write("TITLE Trained POI Detection Kernel\n")
        f.write(f"MATRIX {dimension}\n")

        for i in range(dimension):
            for j in range(dimension):
                f.write(f"{kernel[i][j]} ")
            f.write("\n")
        
        f.write(f"DIVISOR {dimension * dimension}\n")
        f.write('TYPE P\n')

    print(f"Sucessfully trained and saved filter file to {output}")


def calibrate_color_depth(depth: str, base_color: str, labels: str, output: str, dimension: int = 21):
    """
    Generates a filer file based on the depth and RGB rasters, labelled cork positions, and the square matrix dimension 
    
    :depth The depth raster to use for calculating the ideal kernel
    :base_color The name of the base color array with _r, _g, _b suffixes
    :labels Binary raster where 1 values are the centers of corks
    :output Path to write the filter files to, with suffixes _d, _r, _g, _b (relative paths go in the current mapset directory)
    :dimension Dimension of the kernel in raster pixels
    """

    output = _resolve_output(output)
    channels = "drgb" # Depth, Red, Green, Blue
    dimension += ((dimension - 1) % 2)  # Ensuring dimension is odd
    color_arrays = np.array([np.array(garray.array(f'{base_color.replace("/", "\\")}_{c}'), dtype=np.float64) for c in channels[1:]])
    depth_array = np.array(garray.array(depth.replace("/", "\\")), dtype=np.float64)
    label_array = np.array(garray.array(labels.replace("/", "\\"), null=0), dtype=np.int64)

    n, m = depth_array.shape
    assert (n, m) == label_array.shape

    kernel = np.zeros((len(channels), dimension, dimension), dtype=np.float32)

    window_count = 0
    k = dimension // 2
    for c in range(len(channels)):
        for i in range(n):
            for j in range(m):
                if label_array[i][j]:
                    if k <= i < n - k and k <= j < m - k:
                        if c == 0:
                            # Depth Channel
                            window = depth_array[(i - k):(i + k + 1), (j - k):(j + k + 1)]
                        else:
                            window = color_arrays[c - 1][(i - k):(i + k + 1), (j - k):(j + k + 1)]
                        kernel[c] += (window - np.nanmin(window))
                        window_count += 1
    
    kernel /= window_count
    for c in range(len(channels)):
        kernel[c] -= np.mean(kernel[c])  # Extremely important to have a zero-sum kernel

    output = os.path.splitext(output)[0]  # Removing file extension
    for c_idx, c in enumerate(channels):
        with open(f'{output}_{c}.txt', "w") as f:
            f.write(f"TITLE Trained POI Detection Kernel {c}\n")
            f.write(f"MATRIX {dimension}\n")

            for i in range(dimension):
                for j in range(dimension):
                    f.write(f"{kernel[c_idx][i][j]} ")
                f.write("\n")
            
            f.write(f"DIVISOR {dimension * dimension}\n")
            f.write('TYPE P\n')

    print(f"Sucessfully trained and saved filter file to {output}")
