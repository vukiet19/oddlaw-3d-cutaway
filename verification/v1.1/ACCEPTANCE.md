# Nghiệm thu OddLaw 3D Cutaway Playbook v1.1.0

Ngày 27/11/2026, trên máy Windows của OddLaw. Bản mẫu đi từ YAML đến MP4 và thumbnail bằng lệnh sản xuất thông thường, sau khi chuyển thư viện khỏi ổ D. Lượt này dựng mới cả ba shot và dùng lại bundle JavaScript. [Video](../../showcase/v1.1/butterfly-valve/final.mp4) · [Thumbnail](../../showcase/v1.1/butterfly-valve/thumbnail.jpg) · [Chín khung trích từ video](../../showcase/v1.1/butterfly-valve/qa_contact.jpg) · [Manifest](../../showcase/v1.1/butterfly-valve/manifest.json)

| Phần đã kiểm | Kết quả |
|---|---|
| Xuất tập van bướm | Three.js 52 khung, Blender 53 khung, Three.js 54 khung. Giải mã đủ 159 khung ở 1080 × 1920, 24 fps. Track H.264 và AAC cùng dài 6,625 giây. Bìa JPEG cùng kích thước. 98,179 giây từ lúc đọc YAML đến khi đo kiểm và lập hồ sơ, gồm 4,513 giây chuẩn bị thoại và kiểm đầu vào. |
| Liên tục giữa các cảnh | Khung 51–52 nối lúc van đóng. Khung 104–105 nối lúc đĩa van đã xoay 90°. Cảnh cuối dùng lại tư thế đã đạt. Kiểm bằng dữ liệu cảnh và ảnh trích từ MP4. |
| Diễn hoạt mặt cắt | Cùng mặt cắt chạy qua khối cầu, ống cong và hạt chỉ thị. Ba lần đo giao/hợp của vùng vật thể (IoU) ở đầu, giữa và cuối lần lượt là 96,23%, 97,98% và 96,96%, ở 448 × 336. Độ lệch tâm lớn nhất là 2,809 px. Viền và sắc độ vẫn khác giữa hai renderer. [Ảnh đối chiếu](visual/section-release/comparison.jpg) · [Phép đo](visual/section-release/comparison.json) |
| Bóng, AO, nét viền GLB | Kiểm bằng cách bật riêng từng hiệu ứng trên cùng cảnh có vỏ GLB, tấm trong và bệ nhận bóng. Cả sáu phép so với bản tắt hiệu ứng đều cho chênh lệch pixel. Chỉnh khoảng bù bóng đã khử vân trên mặt cắt phẳng khi thử ở cùng góc máy. [Bảng hình](visual/look-board.jpg) · [Số đo](visual/look-metrics.json) |
| Thoại và karaoke | Tập mẫu khớp 15/15 từ, gồm “ninety”. Kéo dài câu đầu làm cue ở cảnh mở van dời tự động từ khung 105 sang 178. Mặt nạ nét chữ giữ nguyên ở cả năm lần đổi từ tô sáng trong phép thử kerning. [Phụ đề của master](../../showcase/v1.1/butterfly-valve/captions.json) |
| Timeline nhiều cảnh | Bài thử dựng timeline với 24 câu đọc thật và 24 cue tương đối. Tất cả mốc khớp trên 1.366 khung, đến cảnh cuối cụm trục vẫn giữ 90°. Bài này kiểm lập lịch và tư thế. Video đã xuất và xem ở trên có ba cảnh. [Kết quả](timeline-check.txt) · [Chạy lại phép thử](../../quality/check_timeline.py) |
| Tương thích YAML cũ | Tập van với YAML v1.0, WAV thu sẵn, thời lượng cố định và không khai báo `look` dựng đủ 216 khung. Hình và tiếng cùng 9,000 giây. [Manifest 9 giây](../../archive/render-runs/verification/v1.1/legacy/butterfly-valve/20261127T024450Z-14e35f1342/manifest.json) |

Trong phép thử chỉ thay tiêu đề ảnh bìa, engine dùng lại cả ba shot đã dựng. Bìa mới có SHA-256 khác. File MP4, toàn bộ khung hình đã giải mã, track âm thanh đã giải mã và JSON phụ đề đều khớp bản xuất chính. Giọng Kokoro khởi tạo với cùng seed trong từng lượt. [Kết quả thử sửa bìa](thumbnail-edit.json) · [Chương trình đối chiếu](../../quality/check_cover_edit.py)

### Đọc kết quả tốc độ

Bài đo dùng đúng hai shot Three.js 72 + 72 khung ở 1080 × 1920. Mỗi phiên đều ghi đủ 144 ảnh PNG mới. Cột nóng dùng lại bundle đã biên dịch. TTS, Blender và ghép MP4 được đo riêng trong tập hoàn chỉnh. Bốn file dùng làm đối chứng v1.0 khớp SHA-256 với hồ sơ phát hành trước.

| Lượt đo | v1.0 | v1.1 biên dịch bundle mới | v1.1 dùng lại bundle |
|---|---:|---:|---:|
| Trước khi chuyển thư viện | 60,943 s | 23,839 s | 12,429 s |
| Bản phát hành trên bộ thư viện đang hoạt động | 47,685 s | 20,899 s | 10,598 s |

Cả hai lượt ghi nhận mức chênh tối đa 1/255 trên mỗi kênh màu khi so lại toàn bộ 144 khung giữa hai phiên bản. Với bộ thư viện đang hoạt động, lần biên dịch đầu nhanh gấp 2,28 lần và lần tái dùng bundle nhanh gấp 4,50 lần so với v1.0 trong cùng bài đo. Thời gian trên máy phụ thuộc tải CPU/GPU và vị trí thư viện. [Kết quả phát hành](performance/benchmark-release.json) · [Dữ liệu trước khi chuyển](performance/benchmark.json) · [Chương trình đo](performance/benchmark.py)
