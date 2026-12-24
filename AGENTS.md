
# [AGENTS.md](http://AGENTS.md)

## Trước khi làm

- Đọc phần tổng quan, cấu trúc thư mục và cách chạy/test trong [`README.md`](http://README.md). Chỉ đọc các phần khác khi công việc cần đến.
- Trả lời bằng tiếng Việt.
- Yêu cầu chưa rõ hoặc mâu thuẫn với README thì hỏi lại.

## Phạm vi

- Chỉ sửa file trong repo này và liên quan đến việc được giao.
- Thấy vấn đề ngoài phạm vi thì ghi chú lại, không tự sửa.
- Không đưa mật khẩu, token, file `.env` vào code hoặc commit.

## Phải hỏi trước

- Xóa hoặc đổi tên file.
- Thêm thư viện mới.
- Lệnh có thể làm mất code hoặc lịch sử: `reset --hard`, `clean`,

  `checkout -- <file>`, `restore`, `rebase`.

## Branch

- Mỗi chức năng một branch, tạo từ `origin/main` mới nhất (fetch trước).
- Tên: `<loại>/<mô-tả-ngắn>`, ví dụ `docs/linux-notes`, `feat/port-scanner`.
- Không làm trực tiếp trên `main`.
- Nếu đang có thay đổi chưa commit, dừng lại và hỏi.

## Commit, push, merge

- Không tự commit, push hoặc merge khi chưa được yêu cầu.
- Không bao giờ push thẳng lên `main`. Chỉ merge vào `main` qua Pull Request.
- Git hook trong `.githooks/` chặn commit trên `main` và push lên `main` (bật bằng `make hooks`).
  Không dùng `--no-verify` để vượt qua.
- Commit message theo Conventional Commits.
- Không thêm tên AI vào commit hoặc PR (`Co-Authored-By`, dòng attribution).

## Khi làm xong

- Chạy kiểm tra: `<điền lệnh test/lint của repo>`. Nếu không chạy được thì nói rõ.
- Báo lại:
  1. Tóm tắt ngắn những gì đã thay đổi.
  2. Commit message.
  3. Lệnh git để tôi tự commit, push và mở PR.

