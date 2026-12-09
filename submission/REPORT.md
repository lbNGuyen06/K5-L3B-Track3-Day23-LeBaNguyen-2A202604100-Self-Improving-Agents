# Báo cáo quyết định

## Điều kiện đo

| Mục | Ghi nhận |
|---|---|
| Mode và model thực dùng | `mock` (offline, 0 USD). Model ghi trong trace: `qwen/qwen3-coder-30b-a3b-instruct` (mặc định của lab). |
| Lý do chọn ngưỡng trước val | Chọn giá trị mặc định của template, khóa trước khi chạy val: `min_net_gain` = 4 (4/40 cặp = +10 pp, đủ rõ để không phải nhiễu của 1–2 bài); `max_broken` = 2 (cho phép tối đa 2 bài bị làm hỏng, để không quá nới lỏng so với mức tăng ròng); `max_protected_broken` = 0 và `max_critical` = 0 (cố định theo BENCHMARK); `max_token_increase_pct` = 20 (giữ dưới mức 25 % để không cải thiện bằng cách nhồi context); `require_significance` = false, alpha 0,10 (vẫn báo p và CI). Chưa xem kết quả val khi chọn. |
| Có dùng ứng viên mẫu hoặc sửa tay không | Không dùng `candidates/example_v1` và không sửa tay diff. `candidates/v1` sinh bằng `python run.py propose` từ `submission/idea.json`. Câu `lesson` và `hypothesis` được soạn với sự hỗ trợ của AI, khai báo ở REFLECTION câu 4. |

## Bảng từ bằng chứng

Chạy `python run.py report-tables` để sinh bảng sau. Không sửa tay.

<!-- tables:auto -->
| Chỉ số | Kết quả |
|---|---|
| Ứng viên | v1 |
| Tệp thay đổi | system_prompt.md |
| SHA-256 cấu hình v0 | 964ede15b100d6215f1234a16d2165c93deacaf6119de153417ed8f2e63e973c |
| SHA-256 cấu hình ứng viên | 179ec6547fa0ee80f0bbdfa3ea39eb2ee1dd38c4a7a80c65db984ba5858e6232 |
| Cụm dev | chunk:edge_empty (3), dedupe:edge_order (3), moving_average:edge_window (3) |
| Dự đoán Δpass | 6.0 pp |
| Dự đoán Δtoken | 6.7 % |
| Cùng đạt / cải thiện b / hồi quy c / cùng trượt | 17 / 8 / 3 / 12 |
| Hồi quy protected | 2 |
| Δpass | 12,50 pp |
| McNemar exact p | 0,2266 |
| Khoảng tin cậy 90 % | 0,00 đến 25,00 pp |
| Δtoken | 7,09 % |
| Quyết định | REJECT |
| Rollback | v0, smoke 3/3 |
<!-- /tables:auto -->

## Lập luận

| Mục | Phân tích |
|---|---|
| Mỗi câu thêm vào dựa trên bằng chứng dev nào (task_id, bạn thấy gì) | Câu 1 của lesson (reject empty input and a nonpositive size) bám theo issue của `dev-chunk-50ce085b3a`, `dev-chunk-5a0b7d48d0`, `dev-chunk-f227677edf`. Trace dev v0 (`results/runs/v0-dev.jsonl`) cho thấy ở cả 3 tác vụ, suite visible pass còn suite evaluator trượt tag `edge_empty`. Câu 2 (keep the final partial batch) theo cùng issue. Không câu nào lấy từ val, evaluator hay `candidates/example_v1`. |
| Quyết định là gì, mỗi lý do ứng với ngưỡng nào | REJECT, mã thoát 1. (a) b − c = 5 ≥ min_net_gain 4: đạt. (b) c = 3 > max_broken 2: vi phạm. (c) c_protected = 2 > 0: vi phạm. (d) critical = 0 ≤ 0: đạt. (e) Δtoken 7,09 % ≤ 20 %: đạt. (f) require_significance = false nên không xét p = 0,2266. Gate ghi hai lý do: số bài bị làm hỏng vượt ngưỡng, và có 2 bài protected bị làm hỏng. |
| Δpass và Δtoken: dự đoán so với đo thật | Δpass: dự đoán +6,0 pp, đo +12,50 pp. Dự đoán dựa trên 5 tác vụ chunk trong val và giả định khoảng một nửa được sửa. Đo được 4 bài chunk đổi từ trượt sang đạt (+10 pp), cộng 4 bài ngoài chunk đổi sang đạt và 3 bài đạt sang trượt. Δtoken: dự đoán +6,7 %, đo +7,09 %, lệch 0,4 điểm phần trăm. |
| Bài nào đổi đạt/trượt, thuộc nhóm lỗi nào. Nêu ít nhất một bài bị làm hỏng (c), nếu không có ghi c = 0 | b = 8: bốn bài chunk (`val-chunk-09ac7d7dec`, `val-chunk-0cb759c88b`, `val-chunk-3877a78313`, `val-chunk-aca6163b3d`) và bốn bài ngoài chunk (`val-merge-config-ab1d9cd77f`, `val-normalize-name-9e8f1ddaab`, `val-paginate-2f5a39369a`, `val-parse-ts-8ddd7cdd5c`). c = 3: `val-paginate-0e8af1df35` (protected), `val-round-money-1df8f3af68` (protected) và `val-paginate-f342dc4d55`. Lesson nhắm họ chunk và đúng là sửa được chunk. Hai bài protected bị hỏng thuộc paginate và round_money, không nằm trong lesson. Chưa có bằng chứng dev nào giải thích vì sao các bài ngoài chunk đổi kết quả, nên không kết luận về chúng. |
| Val còn hạn chế gì (ít mẫu, thiên lệch khi chọn ứng viên) | Val có 40 tác vụ, 8 protected, mỗi họ 5 bài. Mẫu nhỏ: CI 90 % là [0; 25] pp và p = 0,23. Chỉ thử một ứng viên nên ít thiên lệch chọn ứng viên, nhưng lesson được viết sau khi xem trace dev. Chỉ đo ở mode mock trên tác vụ tự sinh, chưa đo model live. |
| Held-out so với val, chưa có thì ghi CHƯA ĐO | CHƯA ĐO. Giảng viên đo sau freeze. Điểm khóa là `results/FREEZE.json` (active v0, commit 69b25b6). |
| Bước tiếp theo và cách kiểm chứng | Giữ ACTIVE ở v0 vì gate REJECT. Lần lặp sau: đọc issue các họ paginate và round_money trên dev để giữ hành vi protected, và viết lesson hẹp hơn chỉ cho chunk. Dùng val mới hoặc held-out cho ứng viên mới, vì val này đã được xem. Kiểm chứng: gate phải cho c_protected = 0 và c ≤ 2 trước khi xét release. |
