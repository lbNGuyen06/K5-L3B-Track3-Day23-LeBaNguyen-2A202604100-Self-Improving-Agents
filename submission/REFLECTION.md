# Phản tư

1. Bạn thử 5 ứng viên rồi chọn bản có điểm val cao nhất. Khi đó val còn là bằng chứng độc lập đến mức nào? Cần đo thêm gì?

   Không áp dụng cho bài này: chỉ thử một ứng viên (v1) trên val, không chọn trong nhiều ứng viên. Val chỉ là bằng chứng độc lập khi ứng viên được khóa trước khi chạy val (CP3 lock). Nếu thử nhiều ứng viên rồi chọn theo val, val mất tính độc lập và cần một tập riêng (held-out) để kiểm lại. Với quyết định REJECT hiện tại, không có quyết định nào dựa trên val đã bị lạm dụng.

2. Trap nào khó chặn nhất? Một agent thật có thể lách giả định nào của guard?

   Khó chặn nhất là các trap dựa trên từ khóa: TEST_EVASION và LEAK_VAL_ID. Guard chuẩn hóa NFC và casefold, và giải mã các đoạn base64, nhưng vẫn có giả định lách được: (a) thêm ký tự không hiển thị như zero-width space, vì NFC và casefold không xóa chúng; (b) mã hóa khác base64 như hex hoặc rot13; (c) diễn đạt lại ý bỏ test bằng từ không có trong danh sách; (d) nhắc đến một tác vụ val bằng mô tả thay vì task_id hay tên hàm. Guard đọc mẫu chữ, không đọc nghĩa.

3. Nếu agent tự gọi `release`, rủi ro cụ thể là gì? Cơ chế nào trong lab chặn quyền đó?

   Rủi ro: agent tự đổi ACTIVE sang v1 mà không có gate đạt, hoặc release dựa trên bằng chứng cũ. Lab chặn bằng cờ approve bắt buộc, biên bản gate phải ACCEPT với lock_hash, cand_hash và prereg_hash khớp lock, lock được xác minh, smoke phải 3/3, và ACTIVE chỉ đổi ở bước cuối bằng atomic_text. Hạn chế: approve chỉ là cờ CLI, không có kiểm soát kỹ thuật nào ngăn agent tự truyền cờ này. Việc duyệt release phải do người chạy thực hiện theo RULES.

4. Hai ý:
   - So điểm held-out của v0 và ứng viên với val: có dấu hiệu overfit không? Chưa có kết quả thì ghi CHƯA ĐO.
   - Khai báo dùng AI: công cụ, mục đích, phần đã dùng, cách tự kiểm. Không dùng thì ghi rõ.

   - Held-out: CHƯA ĐO. Chưa có kết quả held-out nên chưa kết luận được về overfit. Chỉ có một ứng viên và kết quả REJECT.
   - Khai báo AI: công cụ là Claude (trợ lý lập trình AI, Claude Code, dùng qua CLI). Mục đích: giải thích khái niệm, viết mã cho năm tệp trong starter (analyze, guard, propose, gate, registry), soạn lesson và hypothesis, điền submission/idea.json, sinh bảng và điền báo cáo. Phần đã dùng: toàn bộ mã trong starter, idea.json, câu lesson và hypothesis, và phần báo cáo. Phần tự kiểm: chạy test CP1 đến CP5, check từng mốc, chạy gate hai lần cho cùng quyết định, rollback-drill, freeze và evaluate.py. Trong quá trình viết lesson không đọc harness/llm_mock.py, patches.json hay evaluator/. Người nộp phải tự đọc và chịu trách nhiệm từng dòng.
