"""Byte-level conformance tests for KServe V2 Binary Tensor Data."""

from __future__ import annotations

import unittest

from inferseal.domain.errors import (
    ProtocolError,
    UnsupportedCapabilityError,
    ValidationError,
)
from inferseal.domain.tensors import BinaryTensorPayload, TensorPayload
from inferseal.protocols.kserve_v2_binary import (
    decode_binary_tensor,
    encode_binary_tensor,
)


class BinaryTensorEncodingTests(unittest.TestCase):
    def test_numeric_types_use_exact_little_endian_bytes(self) -> None:
        fixtures = (
            ("FP16", [1.5, -2.0], "003e00c0"),
            ("FP32", [1.5, -2.0], "0000c03f000000c0"),
            ("FP64", [1.5, -2.0], "000000000000f83f00000000000000c0"),
            ("INT16", [-2, 256], "feff0001"),
            ("UINT16", [1, 65535], "0100ffff"),
            ("INT32", [-2, 256], "feffffff00010000"),
            ("UINT32", [1, 65535], "01000000ffff0000"),
            ("INT64", [-2, 256], "feffffffffffffff0001000000000000"),
            ("UINT64", [1, 65535], "0100000000000000ffff000000000000"),
            ("INT8", [-2, 127], "fe7f"),
            ("UINT8", [0, 255], "00ff"),
            ("BOOL", [True, False], "0100"),
        )
        for datatype, values, expected_hex in fixtures:
            with self.subTest(datatype=datatype):
                tensor = BinaryTensorPayload("tensor", datatype, (2,), values)
                encoded = encode_binary_tensor(tensor)
                self.assertEqual(encoded.hex(), expected_hex)
                decoded = decode_binary_tensor(
                    name="tensor", datatype=datatype, shape=(2,), segment=encoded
                )
                if datatype.startswith("FP"):
                    for actual, expected in zip(decoded.data, values, strict=True):
                        self.assertAlmostEqual(float(actual), float(expected), places=3)
                else:
                    self.assertEqual(decoded.data, tuple(values))

    def test_multidimensional_tensor_is_flattened_in_row_major_order(self) -> None:
        tensor = BinaryTensorPayload("matrix", "INT16", (2, 2), [[1, 2], [3, 4]])
        self.assertEqual(
            encode_binary_tensor(tensor), b"\x01\x00\x02\x00\x03\x00\x04\x00"
        )

    def test_bytes_values_use_uint32_little_endian_length_prefix(self) -> None:
        tensor = BinaryTensorPayload("raw", "BYTES", (3,), [b"", b"\xff\x00", "hé"])
        encoded = encode_binary_tensor(tensor)
        self.assertEqual(
            encoded,
            b"\x00\x00\x00\x00\x02\x00\x00\x00\xff\x00\x03\x00\x00\x00h\xc3\xa9",
        )
        decoded = decode_binary_tensor(
            name="raw", datatype="BYTES", shape=(3,), segment=encoded
        )
        self.assertEqual(decoded.data, (b"", b"\xff\x00", b"h\xc3\xa9"))

    def test_json_tensor_profile_is_not_widened(self) -> None:
        with self.assertRaises(UnsupportedCapabilityError):
            TensorPayload("fp16", "FP16", (1,), [1.5])
        with self.assertRaises(ValidationError):
            TensorPayload("raw", "BYTES", (1,), [b"\xff"])

    def test_rejects_bool_integer_aliases_and_integer_overflow(self) -> None:
        for datatype, value in (
            ("INT8", 128),
            ("UINT8", -1),
            ("INT16", True),
            ("BOOL", 2),
        ):
            with (
                self.subTest(datatype=datatype, value=value),
                self.assertRaises(ValidationError),
            ):
                encode_binary_tensor(BinaryTensorPayload("x", datatype, (1,), [value]))

    def test_rejects_segment_size_mismatch_and_bool_bytes_outside_0_1(self) -> None:
        with self.assertRaises(ProtocolError):
            decode_binary_tensor(name="x", datatype="FP32", shape=(1,), segment=b"\x00")
        with self.assertRaises(ProtocolError):
            decode_binary_tensor(name="x", datatype="BOOL", shape=(1,), segment=b"\x02")

    def test_rejects_truncated_and_trailing_bytes_tensor_segments(self) -> None:
        with self.assertRaises(ProtocolError):
            decode_binary_tensor(
                name="x", datatype="BYTES", shape=(1,), segment=b"\x03\x00"
            )
        with self.assertRaises(ProtocolError):
            decode_binary_tensor(
                name="x", datatype="BYTES", shape=(1,), segment=b"\x00\x00\x00\x00x"
            )

    def test_rejects_unknown_datatypes_and_excessive_shape(self) -> None:
        with self.assertRaises(ProtocolError):
            decode_binary_tensor(
                name="x", datatype="COMPLEX64", shape=(1,), segment=b"12345678"
            )
        with self.assertRaises(ProtocolError):
            decode_binary_tensor(
                name="x",
                datatype="FP32",
                shape=(100,),
                segment=b"\x00" * 400,
                max_elements=10,
            )

    def test_enforces_encoded_segment_byte_limit(self) -> None:
        tensor = BinaryTensorPayload("x", "FP32", (2,), [1.0, 2.0])
        with self.assertRaises(ValidationError):
            encode_binary_tensor(tensor, max_bytes=4)


if __name__ == "__main__":
    unittest.main()


class BFloat16BinaryCodecTests(unittest.TestCase):
    def test_bf16_round_trip_uses_little_endian_raw_words(self) -> None:
        from inferseal.domain.tensors import BinaryTensorPayload
        from inferseal.protocols.kserve_v2_binary import (
            decode_binary_tensor,
            encode_binary_tensor,
        )

        tensor = BinaryTensorPayload(
            name="bf", datatype="BF16", shape=(3,), data=(1.0, -2.0, 0.5)
        )
        encoded = encode_binary_tensor(tensor)
        self.assertEqual(encoded, bytes.fromhex("803f00c0003f"))
        decoded = decode_binary_tensor(
            name="bf", datatype="BF16", shape=(3,), segment=encoded
        )
        self.assertEqual(decoded.data, (1.0, -2.0, 0.5))

    def test_bf16_rejects_non_finite_wire_values(self) -> None:
        from inferseal.domain.errors import ProtocolError
        from inferseal.protocols.kserve_v2_binary import decode_binary_tensor

        with self.assertRaises(ProtocolError):
            decode_binary_tensor(
                name="bf", datatype="BF16", shape=(1,), segment=bytes.fromhex("807f")
            )
