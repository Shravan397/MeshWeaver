import hashlib

import pytest

from meshweaver.tasks.serializer import (
   deserialize_result,
    deserialize_task,
    generate_task_hash,
    serialize_result,
    serialize_task,
    verify_task_hash,
)


def add(a, b):
    return a + b


def test_serialize_deserialize_simple_function():
    serialized_data = serialize_task(add, 10, 20)

    function, args, kwargs = deserialize_task(serialized_data)

    result = function(*args, **kwargs)

    assert result == 30
    assert args == (10, 20)
    assert kwargs == {}


def calculate(a, b, multiplier=1):
    return (a + b) * multiplier


def test_serialize_multiple_arguments():
    serialized_data = serialize_task(
        calculate,
        10,
        20,
        multiplier=3,
    )

    function, args, kwargs = deserialize_task(serialized_data)

    result = function(*args, **kwargs)

    assert result == 90
    assert args == (10, 20)
    assert kwargs == {"multiplier": 3}


def matrix_calculation(matrix, multiplier=2):
    return [[value * multiplier for value in row] for row in matrix]


def test_serialize_complex_function():
    matrix = [
        [1, 2],
        [3, 4],
    ]

    serialized_data = serialize_task(
        matrix_calculation,
        matrix,
        multiplier=3,
    )

    function, args, kwargs = deserialize_task(serialized_data)

    result = function(*args, **kwargs)

    assert result == [
        [3, 6],
        [9, 12],
    ]


def test_generate_task_hash():
    serialized_data = serialize_task(add, 10, 20)

    task_hash = generate_task_hash(serialized_data)

    expected_hash = hashlib.sha256(serialized_data).hexdigest()

    assert task_hash == expected_hash
    assert isinstance(task_hash, str)


def test_corrupted_data_fails_hash_validation():
    serialized_data = serialize_task(add, 10, 20)

    original_hash = generate_task_hash(serialized_data)

    corrupted_data = serialized_data + b"corrupted"

    assert verify_task_hash(corrupted_data, original_hash) is False


def test_incorrect_hash_is_rejected():
    serialized_data = serialize_task(add, 10, 20)

    incorrect_hash = "0" * 64

    assert verify_task_hash(serialized_data, incorrect_hash) is False


def test_invalid_serialized_input():
    with pytest.raises(ValueError, match="Invalid or malformed"):
        deserialize_task(b"invalid serialized data")


def test_serialize_non_callable_input():
    with pytest.raises(TypeError, match="function must be callable"):
        serialize_task("not a function")


def test_deserialize_non_bytes_input():
    with pytest.raises(TypeError, match="serialized_data must be bytes"):
        deserialize_task("invalid")


def test_generate_hash_non_bytes_input():
    with pytest.raises(TypeError, match="serialized_data must be bytes"):
        generate_task_hash("invalid")


def test_verify_invalid_hash_type():
    serialized_data = serialize_task(add, 10, 20)

    assert verify_task_hash(serialized_data, None) is False


def test_verify_correct_hash():
    serialized_data = serialize_task(add, 10, 20)

    expected_hash = hashlib.sha256(serialized_data).hexdigest()

    assert verify_task_hash(serialized_data, expected_hash) is True


def test_serialize_deserialize_result():
    result = {"total": 30, "status": "success"}

    serialized_result = serialize_result(result)
    deserialized_result = deserialize_result(serialized_result)

    assert deserialized_result == result


def test_serialize_deserialize_complex_result():
    result = [[1, 2], [3, 4]]

    serialized_result = serialize_result(result)
    deserialized_result = deserialize_result(serialized_result)

    assert deserialized_result == result


def test_deserialize_result_non_bytes_input():
    with pytest.raises(TypeError, match="serialized_data must be bytes"):
        deserialize_result("invalid")


def test_deserialize_invalid_result():
    with pytest.raises(ValueError, match="Invalid or malformed"):
        deserialize_result(b"invalid result data")
