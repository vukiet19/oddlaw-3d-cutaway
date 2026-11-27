# EXP01 · Hồ sơ gốc của thử nghiệm máy rửa bát

Hai MP4 là bản dựng thực tế của OddLaw trước v1. Tệp bắt đầu bằng `final_short_threejs` dùng Three.js trong Remotion. Tệp bắt đầu bằng `final_short_blender` dùng Blender EEVEE, Freestyle và ghép Remotion. `source/` lưu hai cách dựng, mã đồ họa, lời dẫn, mốc phát âm và nhịp cảnh. Ảnh A/B và JSON ghi lại lần benchmark ban đầu.

QC phát hiện hạt nước tách khỏi vòi quay, đường hồi qua lọc chưa rõ và bộ ảnh QA chung trỏ sang bản render khác với hai MP4 đóng gói. Những điểm này dẫn đến việc thêm hệ cha–con, tập trung dữ liệu cảnh và gắn ảnh QA với từng lượt xuất trong v1. Mã thử nghiệm được lưu để tham khảo lịch sử.

V1 lưu mỗi lần xuất thành một thư mục có định danh riêng. Clip dựng sẵn trong Remotion, Manim hay Blender có thể vào timeline qua `backend: clip`. Nếu tái dùng MP4 đã có phụ đề hoặc nhãn hàn vào hình, hãy xem trước để tránh in chữ hai lần. Đường âm có thể tách ra bằng FFmpeg và gắn ở `audio.file`. Các SFX và nền âm studio dùng trước đây đã có trong `library/sound/`.
