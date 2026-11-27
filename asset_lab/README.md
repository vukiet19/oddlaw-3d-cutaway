# Chuẩn bị mặt cắt cho cả hai renderer

Đối với hình cơ bản, khai báo `cut` trực tiếp trong YAML. Đối với một cụm máy đã có mesh, dùng Blender tạo **một bản GLB mặt cắt có vật liệu riêng tại mặt vừa cắt**. Khai báo tệp đó một lần trong `assets`. Các shot Three.js và Blender sẽ cùng lấy đúng tệp. [Ví dụ ống khuỷu nằm ngang](../library/geometry/elbow.yaml)

## Cắt một mô hình do bạn cung cấp

Từ thư mục playbook, chạy PowerShell dưới đây sau khi gán đường dẫn Blender của máy. Thay hai đường dẫn GLB bằng tệp của tập và một tên đích mới.

```powershell
$b = $env:ODDLAW_BLENDER
& $b -b --factory-startup --python-exit-code 1 -P asset_lab/section_glb.py -- library/geometry/elbow.glb my-elbow.glb --axis z --at 0 --keep negative --cap "#E9A455"
```

- Trục dùng tọa độ **glTF thế giới, Y hướng lên**. Vị trí `--at` tính bằng mét theo tọa độ model, gồm transform lúc xuất GLB. Ví dụ trên giữ nửa `z ≤ 0`. Trong YAML, `cut.side` chọn phía **bị lấy đi** trong hệ **cục bộ của object**. Hai tham số diễn đạt hai thao tác khác nhau.
- Đưa vào các khối kín có chiều dày thật. Vỏ ngoài một lớp tam giác có thể cho mặt cắt sai. Mở bản GLB và dọn hình trùng, lật normal hoặc khâu mép hở trước khi xuất lại. Tệp rig hoặc animation cần xuất một pose tĩnh. Nếu chỉ cắt **vỏ** còn trục vẫn nguyên, xuất GLB riêng của vỏ và gắn trục thành một object riêng trong YAML.
- Tool dùng Boolean Exact, thêm vật liệu sRGB cho mặt mới, giữ vật liệu phần ngoài và biến đổi thế giới của phần còn lại. Tool dừng nếu không có giao cắt tạo mặt mới. Sau khi cắt, kiểm cả hai miệng ống và lòng rỗng ở góc nhìn nghiêng.

## Hai mẫu kèm theo

`library/geometry/elbow.glb` có thành ống, lòng ống và hai đai nối. `elbow_section.glb` là tiết diện qua giữa đường cong. Cả hai được tạo cho OddLaw. Mã nguồn tham số hóa ở `build_elbow.py` dùng Blender để quét hai vòng đồng tâm dọc cung 90°. `elbow.yaml` có hai cảnh nối nhau tại cùng một điểm trên đường tâm ống. Chấm vàng minh họa hướng đi. Tốc độ và áp suất cần dữ liệu hoặc bộ giải riêng khi chúng là đề tài chính.

## Đối chiếu hai renderer trên cùng một shot

```powershell
.\.venv\Scripts\python.exe quality/compare_backends.py library/geometry/elbow.yaml outlet --out build/elbow-compare
```

Xem `comparison.jpg` ở đầu, giữa và cuối chuyển động chuẩn hóa. JSON ghi IoU (độ chồng silhouette, 1 là trùng hoàn toàn), độ lệch tâm theo pixel và độ chênh RGB trong vùng chung. Mặt nạ lấy nền từ bốn góc. Khi vật thể chạm góc, vật thể cùng màu nền hoặc dùng nhiều kính trong, hãy đọc ảnh gốc trước khi dùng chỉ số. Tham số `--require-iou` dành cho các cảnh đã biết mức dao động bình thường. Hãy chọn thư mục đối chiếu mới cho mỗi lần chạy.
