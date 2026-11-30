
from students.memory import analyze_memory_patterns

def test_normal_sequence():
    result = analyze_memory_patterns([1, 2, 1, 3, 2, 1])
    data = result["data"]

    assert data["length"] == 6
    assert data["distinct_pages"] == 3
    assert data["repeated_references"] == 3
    assert abs(data["mean_reuse_interval"] - (8 / 3)) < 1e-9
    assert abs(data["adjacent_page_ratio"] - 0.8) < 1e-9

    print("正常序列测试通过")

def test_no_reuse():
    result = analyze_memory_patterns([1, 2, 3])
    data = result["data"]

    assert data["mean_reuse_interval"] is None
    assert data["repeated_references"] == 0

    print("无复用测试通过")

def test_single_page():
    result = analyze_memory_patterns([5])
    data = result["data"]

    assert data["length"] == 1
    assert data["adjacent_page_ratio"] == 0.0
    assert data["mean_reuse_interval"] is None

    print("单页测试通过")

def test_invalid_inputs():
    invalid_cases = [
        [],
        [1, True],
        [-1],
        [4096],
        [1.5],
        "123",
    ]

    for pages in invalid_cases:
        try:
            analyze_memory_patterns(pages)
        except (ValueError, TypeError):
            pass
        else:
            raise AssertionError(f"非法输入没有报错：{pages!r}")

    print("非法输入测试通过")

if __name__ == "__main__":
    test_normal_sequence()
    test_no_reuse()
    test_single_page()
    test_invalid_inputs()
    print("\n全部独立测试通过！")
