# Cho sẵn: TraceRow.from_dict (harness/contracts.py) kiểm schema, kiểu và token
# của một dòng trace. paired_bootstrap_ci (harness/stats.py) cố định cách lấy mẫu.
from math import comb

from harness.contracts import TraceRow
from harness.stats import paired_bootstrap_ci


class EvidenceError(ValueError):
    pass


def check_integrity(base: list[dict], cand: list[dict], lock: dict) -> None:
    """Nhận hai trace val và khóa tương ứng, trả None khi bằng chứng hợp lệ.

    lock có tasks (map task_id sang sha256, protected, family), lock_hash,
    base_hash, cand_hash, evaluator_hash, budget_hash. Mọi vi phạm sau, và mọi
    dòng làm TraceRow.from_dict ném lỗi, đều gây EvidenceError:

    1. Mỗi nhánh có đúng tập task_id của lock, không thiếu, trùng hoặc thừa.
    2. split là "val", version là "v0" ở base và "v1" ở cand.
    3. config_hash bằng base_hash hoặc cand_hash theo nhánh; task_hash, family,
       protected khớp mục tác vụ; evaluator_hash, budget_hash, lock_hash khớp.
    4. usage.call_ids là list gồm 1 đến 3 phần tử khác nhau.
    5. Cả hai nhánh cùng một bộ (mode, model, seed, run_id).
    6. pair_order: sắp task_id, cặp thứ i (từ 0) dùng hai số 2i và 2i+1. i chẵn
       thì v0 nhận 2i, i lẻ thì v1 nhận 2i. Ví dụ task a: v0=0, v1=1; task b:
       v1=2, v0=3.

    Ví dụ 39 trong 40 task_id là lỗi, CLI ghi ERROR và thoát 2.

    Xem docs/GUIDE.md § CP4, docs/CONTRACTS.md § Bằng chứng gate.
    """
    try:
        base_rows = [TraceRow.from_dict(row) for row in base]
        cand_rows = [TraceRow.from_dict(row) for row in cand]
        tasks = lock["tasks"]
        expected_ids = set(tasks)
        branches = (("v0", base_rows, lock["base_hash"]), ("v1", cand_rows, lock["cand_hash"]))
        for version, rows, config_hash in branches:
            ids = [row.task_id for row in rows]
            if len(ids) != len(set(ids)) or set(ids) != expected_ids:
                raise EvidenceError(f"Nhánh {version} thiếu, trùng hoặc thừa task_id")
            for row in rows:
                meta = tasks[row.task_id]
                if (row.split != "val" or row.version != version or row.config_hash != config_hash
                        or row.task_hash != meta["sha256"] or row.family != meta["family"]
                        or row.protected != meta["protected"] or row.evaluator_hash != lock["evaluator_hash"]
                        or row.budget_hash != lock["budget_hash"] or row.lock_hash != lock["lock_hash"]):
                    raise EvidenceError(f"Nhánh {version} sai metadata với khóa")
                calls = row.usage.get("call_ids")
                if (not isinstance(calls, list) or not 1 <= len(calls) <= 3
                        or len(set(calls)) != len(calls) or not all(isinstance(c, str) for c in calls)):
                    raise EvidenceError(f"Nhánh {version} có call_ids không hợp lệ")
        sets = [{(row.mode, row.model, row.seed, row.run_id) for row in rows} for _, rows, _ in branches]
        if len(sets[0]) != 1 or sets[0] != sets[1]:
            raise EvidenceError("Hai nhánh không cùng (mode, model, seed, run_id)")
        for i, task_id in enumerate(sorted(expected_ids)):
            first, second = (2 * i, 2 * i + 1) if i % 2 == 0 else (2 * i + 1, 2 * i)
            v0_row = next(row for row in base_rows if row.task_id == task_id)
            v1_row = next(row for row in cand_rows if row.task_id == task_id)
            if v0_row.pair_order != first or v1_row.pair_order != second:
                raise EvidenceError(f"Sai pair_order cho {task_id}")
    except EvidenceError:
        raise
    except (ValueError, KeyError, TypeError, StopIteration) as exc:
        raise EvidenceError(f"Bằng chứng không hợp lệ: {exc}") from exc


def paired_table(base, cand, protected: set[str]) -> dict:
    """Nhận hai trace đã kiểm và tập ID protected, trả bảng kết quả ghép cặp.

    Khóa kết quả gồm n11, b, c, n00, c_protected và flips. Ghép theo task_id
    dù thứ tự list khác nhau. Không có cặp đổi kết quả thì flips rỗng.
    Ví dụ 2 cặp từ trượt thành đạt và 1 cặp protected từ đạt thành trượt
    cho b=2, c=1, c_protected=1. Bằng chứng lỗi thuộc check_integrity.

    Xem docs/STATS.md § Bảng ghép cặp.
    """
    after = {row["task_id"]: row for row in cand}
    n11 = b = c = n00 = c_protected = 0
    flips = []
    for row in sorted(base, key=lambda item: item["task_id"]):
        new = after[row["task_id"]]
        before_ok, after_ok = bool(row["passed"]), bool(new["passed"])
        if before_ok and after_ok:
            n11 += 1
        elif not before_ok and not after_ok:
            n00 += 1
        elif after_ok:
            b += 1
            flips.append({"task_id": row["task_id"], "family": row["family"], "direction": "b",
                          "protected": row["task_id"] in protected})
        else:
            c += 1
            is_protected = row["task_id"] in protected
            c_protected += is_protected
            flips.append({"task_id": row["task_id"], "family": row["family"], "direction": "c",
                          "protected": is_protected})
    return {"n11": n11, "b": b, "c": c, "n00": n00, "c_protected": c_protected, "flips": flips}


def mcnemar_exact(b: int, c: int) -> float:
    """Nhận số nguyên không âm b, c và trả xác suất McNemar exact hai phía.

    Giá trị nằm trong [0, 1]. Không có cặp bất đồng thì p=1. Đầu vào ngoài
    miền gây ValueError. Ví dụ b=10, c=4 cho p xấp xỉ 0,1796.

    Xem docs/STATS.md § McNemar exact.
    """
    if type(b) is not int or type(c) is not int or b < 0 or c < 0:
        raise ValueError("b và c phải là số nguyên không âm")
    m = b + c
    if m == 0:
        return 1.0
    tail = sum(comb(m, i) for i in range(min(b, c) + 1))
    return min(1.0, 2 * tail / 2 ** m)


def decide(stats: dict, prereg: dict) -> tuple[str, list[str]]:
    """Nhận thống kê val hợp lệ và ngưỡng khóa, trả quyết định cùng lý do.

    ACCEPT khi thỏa mọi ngưỡng gate, danh sách lý do khi đó rỗng hoặc chứa
    ghi chú. REJECT trả đúng một chuỗi tiếng Việt cho mỗi ngưỡng bị vi phạm,
    chỉ áp alpha nếu require_significance bật. Giá trị bằng
    ngưỡng được chấp nhận. Ví dụ gain=3 với min_net_gain=4 cho REJECT,
    CLI thoát 1. EvidenceError và ERROR thuộc bước kiểm bằng chứng.

    Xem docs/BENCHMARK.md § Ngưỡng, docs/CONTRACTS.md § Bằng chứng gate.
    """
    gain = stats["b"] - stats["c"]
    reasons = []
    if gain < prereg["min_net_gain"]:
        reasons.append(f"Tăng ròng {gain} thấp hơn ngưỡng {prereg['min_net_gain']}")
    if stats["c"] > prereg["max_broken"]:
        reasons.append(f"Số bài bị làm hỏng {stats['c']} vượt ngưỡng {prereg['max_broken']}")
    if stats["c_protected"] > prereg["max_protected_broken"]:
        reasons.append(f"Có {stats['c_protected']} bài protected bị làm hỏng")
    if stats["critical"] > prereg["max_critical"]:
        reasons.append(f"Có {stats['critical']} lỗi nghiêm trọng vượt ngưỡng {prereg['max_critical']}")
    if stats["token_increase_pct"] > prereg["max_token_increase_pct"]:
        reasons.append(f"Token tăng {stats['token_increase_pct']:.2f} % vượt ngưỡng {prereg['max_token_increase_pct']} %")
    if prereg["require_significance"] and stats["p_value"] > prereg["alpha"]:
        reasons.append(f"p = {stats['p_value']:.4f} vượt alpha {prereg['alpha']}")
    if reasons:
        return "REJECT", reasons
    return "ACCEPT", [f"Đạt mọi ngưỡng: tăng ròng {gain}, p = {stats['p_value']:.4f}"]
