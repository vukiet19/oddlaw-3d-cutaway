# Nghiệm thu OddLaw 3D Cutaway Playbook v1.0.0

**Ngày 26/11/2026, trên workstation của OddLaw.** Hai bản dưới đây được dựng qua lệnh `oddlaw.cmd render` với YAML hiện tại, dùng cả Three.js và Blender trong từng tập. Lượt nghiệm thu cuối chạy lại hình 3D với cache shot tắt. H.264/AAC, JPEG và contact sheet đến từ cùng lần xuất.

| Tập kiểm tra | Kết quả | Tệp của lượt chính thức |
|---|---|---|
| Van bướm, dọc, Three → Blender → Three | 1080 × 1920, 216 khung ở 24 fps, hình và tiếng đều 9,000 giây. Có vỏ GLB, mặt cắt CSG, bộ phận con quay quanh trục, WAV và chữ sáng theo từ. | [MP4](../showcase/v1.0/butterfly-valve/final.mp4) · [Bìa](../showcase/v1.0/butterfly-valve/thumbnail.jpg) · [Contact sheet](../showcase/v1.0/butterfly-valve/qa_contact.jpg) · [Manifest](../showcase/v1.0/butterfly-valve/manifest.json) |
| Ống khuỷu, ngang, Three → Blender | 960 × 540, 84 khung ở 24 fps, 3,500 giây. Hai shot dùng chung GLB có chiều dày, lớp lót, đai nối và vật liệu ở mặt cắt. Hạt đi liên tục qua chỗ chuyển renderer. Track âm thanh im lặng theo YAML. | [MP4](../showcase/v1.0/elbow-section/final.mp4) · [Bìa](../showcase/v1.0/elbow-section/thumbnail.jpg) · [Contact sheet](../showcase/v1.0/elbow-section/qa_contact.jpg) · [Manifest](../showcase/v1.0/elbow-section/manifest.json) |

## Hình, chuyển động và tiếng

- **Tư thế của van.** Góc ba phần tư đầu tiên khiến mặt đĩa khi mở trông rộng hơn lúc đóng. Bản chính thức nhìn gần dọc lòng ống. Ở tư thế đóng, người xem thấy toàn bộ mặt đĩa; khi mở, chỉ còn cạnh mỏng ngang đường nhìn. Trục van, tay gạt và đĩa quay cùng nhau. Vòng thân và mặt cắt đứng yên. Ảnh bìa dùng đúng frame 38 của cảnh quay trục. [Ba tư thế, hai renderer](valve-axial/comparison.jpg)
- **So sánh cùng frame.** Đã render đầu, giữa và cuối của cùng chuyển động qua hai backend. Với van ở 360 × 640, IoU đường bao là 0,9796–0,9836, độ lệch trọng tâm 0,56–0,70 px. Với ống khuỷu ở 640 × 360, IoU là 0,9850–0,9856, lệch 0,18–0,23 px. Khác biệt còn thấy ở nét ngoài và ánh sáng cạnh. Đây là phép đo trên vật thể và góc máy đã nêu. [Số liệu van](valve-axial/comparison.json) · [Số liệu ống](elbow-parity/comparison.json) · [Hai cách render lòng ống](elbow-parity/comparison.jpg)
- **Chữ và đường đi.** Đã hạ vùng caption ở bố cục ngang sau khi phiên bản đầu che hạt tại cửa vào. Trên van, so sánh frame các shot và xem bìa ở kích thước điện thoại cho thấy thân van, mép cắt và chữ vẫn phân biệt được. Kiểm file hình và tiếng bằng FFmpeg. Chưa thẩm âm trên loa điện thoại thật.
- **Căn từ.** Model Faster-Whisper chạy cục bộ. Trong 15 từ của tập van, 14 từ khớp trực tiếp sau chuẩn hóa, 1 từ ở cảnh quay trục cần đối chiếu lại bằng tai. Từ trên hình luôn lấy theo transcript của tập. Hạt xanh là đường đi minh họa trong trạng thái mở. [Mốc từ và số từ nội suy](../showcase/v1.0/butterfly-valve/captions.json) · [Phạm vi cơ chế và nguồn van](../examples/butterfly_valve/references/mechanism.md)

## Vận hành

- **Một lượt chạy không dùng cache hình.** Wall time tính từ bước audio đến khi hoàn tất kiểm tra master là 84,396 giây cho van và 37,711 giây cho ống. Hai tiến trình chạy đồng thời trên cùng máy. Số liệu gồm cạnh tranh tài nguyên và phục vụ dự toán sơ bộ cho hai mẫu này. Khi bật cache, đã kiểm rằng cả hai backend dùng lại frame gốc qua thay đổi lớp chữ.
- **Các đường vào.** Đã thử YAML không có asset 3D ngoài, GLB tĩnh, mặt cắt primitive, render clip có sẵn, track im lặng, WAV thu trước và Kokoro. Một bài riêng dùng hai đoạn clip, TTS, SFX chỉnh gain/độ trễ và căn từ tự động, đã xuất và giải mã đủ 72 khung ở 24 fps. Đầu vào có key trùng, đường dẫn vượt thư mục tập, GLB hỏng, câu nói quá dài và track chữ vượt thời lượng đều báo lỗi.
- **Quyền sử dụng.** Cấu hình trên máy dùng Python, Node dependencies, font, model giọng và model căn từ trong playbook. Blender, Chrome, Node.js và FFmpeg dùng bản đã cài trên máy. Thư mục kết quả của mỗi lượt riêng biệt. Lượt thành công lưu định danh, nguồn vào và hash. Các thư mục `showcase/`, `release/` và `verification/render/` nếu còn trên máy là các vòng kiểm thử trước khi chốt. Chọn `masters/` hoặc liên kết trong bảng khi duyệt v1.
