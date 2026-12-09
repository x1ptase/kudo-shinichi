# Quy tắc cho AI agent

## File

- Không xóa file khi chưa hỏi và được đồng ý.

## Branch

- Không làm trực tiếp trên `main`.
- Mỗi phần, mỗi chức năng làm trên một branch riêng.
- Tạo branch mới từ `main` mới nhất (`git fetch` trước).
- Đặt tên theo dạng `<loại>/<mô-tả-ngắn>`, ví dụ `docs/linux-notes`, `feat/port-scanner`.

## Commit và push

- Mặc định không tự commit, không tự push. Làm xong thì gửi commit message và các lệnh git để người dùng tự chạy.
- Chỉ commit hoặc push khi người dùng yêu cầu rõ ràng, và chỉ cho lần yêu cầu đó.
- Commit message không kèm thông tin author của AI (không `Co-Authored-By`, không dòng attribution).

## Merge

- Chỉ merge vào `main` qua Pull Request.
- Không merge thẳng ở máy, không push thẳng lên `main`.
