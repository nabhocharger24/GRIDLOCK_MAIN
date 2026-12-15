import numpy as np


def semicircle_generator(radius, steps, reverse=False):
    """Generates a semicircle path with specified radius and steps.

    Args:
        radius (float): The radius of the semicircle.
        steps (int): The number of steps in the path. Must be divisible by 4.
        reverse (bool, optional): Whether to reverse the path. Defaults to False.

    Returns:
        numpy.ndarray: A 2D array representing the semicircle path.
        The shape of the array is (steps, 3), where:
            - steps is the number of steps in the path.
            - 3 is the number of coordinates (x, y, z).

    Raises:
        AssertionError: If steps is not divisible by 4.
    """
    assert (steps % 4) == 0
    halfsteps = int(steps / 2)

    step_angle = np.pi / halfsteps

    result = np.zeros((steps, 3))
    halfsteps_array = np.arange(halfsteps)

    # first half, move backward (only y change)
    result[:halfsteps, 1] = radius - halfsteps_array * radius * 2 / (halfsteps)

    # second half, move forward in semicircle shape (y, z change)
    angle = np.pi - step_angle * halfsteps_array
    result[halfsteps:, 1] = radius * np.cos(angle)
    result[halfsteps:, 2] = radius * np.sin(angle)

    result = np.roll(result, int(steps / 4), axis=0)

    if reverse:
        result = np.flip(result, axis=0)
        result = np.roll(result, 1, axis=0)

    return result


def semicircle2_generator(steps, y_radius, z_radius, x_radius, reverse=False):
    """Generates a semicircle path with specified radius and steps,
        with movement in x, y, and z axes.

    Args:
        steps (int): The number of steps in the path. Must be divisible by 4.
        y_radius (float): The radius of the semicircle in the y-axis.
        z_radius (float): The radius of the semicircle in the z-axis.
        x_radius (float): The radius of the semicircle in the x-axis.
        reverse (bool, optional): Whether to reverse the path. Defaults to False.

    Returns:
        numpy.ndarray: A 2D array representing the semicircle path.
        The shape of the array is (steps, 3), where:
            - steps is the number of steps in the path.
            - 3 is the number of coordinates (x, y, z).

    Raises:
        AssertionError: If steps is not divisible by 4.
    """
    assert (steps % 4) == 0
    halfsteps = int(steps / 2)

    step_angle = np.pi / halfsteps

    result = np.zeros((steps, 3))
    halfsteps_array = np.arange(halfsteps)

    # first half, move backward (only y change)
    result[:halfsteps, 1] = y_radius - halfsteps_array * y_radius * 2 / (halfsteps)

    # second half, move forward in semicircle shape (x, y, z change)
    angle = np.pi - step_angle * halfsteps_array
    result[halfsteps:, 0] = x_radius * np.sin(angle)
    result[halfsteps:, 1] = y_radius * np.cos(angle)
    result[halfsteps:, 2] = z_radius * np.sin(angle)

    result = np.roll(result, int(steps / 4), axis=0)

    if reverse:
        result = np.flip(result, axis=0)
        result = np.roll(result, 1, axis=0)

    return result


def get_rotate_x_matrix(angle):
    """Returns a 4x4 rotation matrix for rotation around the x-axis.

    Args:
        angle (float): The angle of rotation in degrees.

    Returns:
        numpy.ndarray: A 4x4 rotation matrix.
    """
    angle = np.deg2rad(angle)
    c, s = np.cos(angle), np.sin(angle)
    return np.array(
        [
            [1.0, 0.0, 0.0, 0.0],
            [0.0, c, -s, 0.0],
            [0.0, s, c, 0.0],
            [0.0, 0.0, 0.0, 1.0],
        ],
        dtype=float,
    )


def get_rotate_y_matrix(angle):
    """Returns a 4x4 rotation matrix for rotation around the y-axis.

    Args:
        angle (float): The angle of rotation in degrees.

    Returns:
        numpy.ndarray: A 4x4 rotation matrix.
    """
    angle = np.deg2rad(angle)
    c, s = np.cos(angle), np.sin(angle)
    return np.array(
        [
            [c, 0.0, s, 0.0],
            [0.0, 1.0, 0.0, 0.0],
            [-s, 0.0, c, 0.0],
            [0.0, 0.0, 0.0, 1.0],
        ],
        dtype=float,
    )


def get_rotate_z_matrix(angle):
    """Returns a 4x4 rotation matrix for rotation around the z-axis.

    Args:
        angle (float): The angle of rotation in degrees.

    Returns:
        numpy.ndarray: A 4x4 rotation matrix.
    """
    angle = np.deg2rad(angle)
    c, s = np.cos(angle), np.sin(angle)
    return np.array(
        [
            [c, -s, 0.0, 0.0],
            [s, c, 0.0, 0.0],
            [0.0, 0.0, 1.0, 0.0],
            [0.0, 0.0, 0.0, 1.0],
        ],
        dtype=float,
    )


def matrix_mul(m, pt):
    """Multiplies a 4x4 matrix with a 3D point.

    Args:
        m (numpy.ndarray): A 4x4 matrix.
        pt (list): A 3D point represented as a list of three coordinates.

    Returns:
        list: The result of the matrix multiplication, represented as a list of three coordinates.
    """
    ptx = np.append(np.asarray(pt, dtype=float), 1.0)
    return (np.asarray(m, dtype=float) @ ptx)[:3].tolist()


def path_rotate_x(path, angle):
    """Rotates a path around the x-axis.

    Args:
        path (numpy.ndarray): A 2D array representing the path.
            The shape of the array is (steps, 3), where:
                - steps is the number of steps in the path.
                - 3 is the number of coordinates (x, y, z).
        angle (float): The angle of rotation in degrees.

    Returns:
        numpy.ndarray: The rotated path.
    """
    ptx = np.hstack([path, np.ones((path.shape[0], 1))])
    return (ptx @ get_rotate_x_matrix(angle).T)[:, :-1]


def path_rotate_y(path, angle):
    """Rotates a path around the y-axis.

    Args:
        path (numpy.ndarray): A 2D array representing the path.
            The shape of the array is (steps, 3), where:
                - steps is the number of steps in the path.
                - 3 is the number of coordinates (x, y, z).
        angle (float): The angle of rotation in degrees.

    Returns:
        numpy.ndarray: The rotated path.
    """
    ptx = np.hstack([path, np.ones((path.shape[0], 1))])
    return (ptx @ get_rotate_y_matrix(angle).T)[:, :-1]


def path_rotate_z(path, angle):
    """Rotates a path around the z-axis.

    Args:
        path (numpy.ndarray): A 2D array representing the path.
            The shape of the array is (steps, 3), where:
                - steps is the number of steps in the path.
                - 3 is the number of coordinates (x, y, z).
        angle (float): The angle of rotation in degrees.

    Returns:
        numpy.ndarray: The rotated path.
    """
    ptx = np.hstack([path, np.ones((path.shape[0], 1))])
    return (ptx @ get_rotate_z_matrix(angle).T)[:, :-1]


def inverse_kinematics(dest, config):
    """Calculates the joint angles for each leg of the hexapod to reach a desired destination.

    Args:
        dest (numpy.ndarray): A 3D array representing the desired destination coordinates
            for each leg. The shape of the array is (6, 3), where:
                - 6 is the number of legs.
                - 3 is the number of coordinates (x, y, z).
        config (dict): A dictionary containing the hexapod's configuration parameters.
            The dictionary should contain the following keys:
                - "legMountX": A list of x-coordinates for the leg mounts.
                - "legMountY": A list of y-coordinates for the leg mounts.
                - "legRootToJoint1": The distance from the leg root to joint 1.
                - "legJoint1ToJoint2": The distance from joint 1 to joint 2.
                - "legJoint2ToJoint3": The distance from joint 2 to joint 3.
                - "legJoint3ToTip": The distance from joint 3 to the leg tip.
                - "legMountAngle": A list of angles for the leg mounts in degrees.
                - "legScale": A list of scaling factors for each leg's joint angles.

    Returns:
        numpy.ndarray: A 3D array representing the joint angles for each leg.
        The shape of the array is (6, 3), where:
            - 6 is the number of legs.
            - 3 is the number of joint angles (j1, j2, j3).
    """
    mount_x = np.array(config["legMountX"])
    mount_y = np.array(config["legMountY"])
    root_j1 = config["legRootToJoint1"]
    j1_j2 = config["legJoint1ToJoint2"]
    j2_j3 = config["legJoint2ToJoint3"]
    j3_tip = config["legJoint3ToTip"]
    mount_angle = np.array(config["legMountAngle"]) / 180 * np.pi
    mount_position = np.zeros((6, 3))
    mount_position[:, 0] = mount_x
    mount_position[:, 1] = mount_y
    leg_scale = np.array(config["legScale"])

    temp_dest = dest - mount_position
    local_dest = np.zeros_like(dest)
    local_dest[:, 0] = temp_dest[:, 0] * np.cos(mount_angle) + temp_dest[:, 1] * np.sin(
        mount_angle
    )
    local_dest[:, 1] = temp_dest[:, 0] * np.sin(mount_angle) - temp_dest[:, 1] * np.cos(
        mount_angle
    )
    local_dest[:, 2] = temp_dest[:, 2]

    angles = np.zeros((6, 3))
    x = local_dest[:, 0] - root_j1
    y = local_dest[:, 1]

    angles[:, 0] = -(np.arctan2(y, x) * 180 / np.pi) + 90

    x = np.sqrt(x * x + y * y) - j1_j2
    y = local_dest[:, 2]
    ar = np.arctan2(y, x)
    lr2 = x * x + y * y
    lr = np.maximum(np.sqrt(lr2), 1e-6)
    cos_a1 = np.clip((lr2 + j2_j3 * j2_j3 - j3_tip * j3_tip) / (2 * j2_j3 * lr), -1.0, 1.0)
    cos_a2 = np.clip((lr2 - j2_j3 * j2_j3 + j3_tip * j3_tip) / (2 * j3_tip * lr), -1.0, 1.0)
    a1 = np.arccos(cos_a1)
    a2 = np.arccos(cos_a2)

    angles[:, 1] = 90 - ((ar + a1) * 180 / np.pi) * leg_scale[:, 1]
    angles[:, 2] = (90 - ((a1 + a2) * 180 / np.pi)) * leg_scale[:, 1] + 90

    return angles


if __name__ == "__main__":
    pt = [0, 1, 0]
