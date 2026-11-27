# Nghiệm thu OddLaw 3D Cutaway Playbook v1.2.0

Ngày 27/11/2026, trên máy Windows của OddLaw. Đợt kiểm tra tập trung vào nét viền, kính, phụ đề và các thành phần minh họa của v1.2.0. Hai mẫu v1.0 và v1.1 được dùng để kiểm tra tương thích.

## Sản phẩm đối chiếu v1.2.0

- **Flagship `butterfly-valve-12`** (`extends`, `theme.safe_zone`, `theme.watermark`, `visible`, `kind: arrow`, `kind: stream`, `callouts` 3D):
  [Video](../../showcase/v1.2/butterfly-valve/final.mp4) · [Thumbnail](../../showcase/v1.2/butterfly-valve/thumbnail.jpg) · [QA Contact](../../showcase/v1.2/butterfly-valve/qa_contact.jpg) · [Manifest](../../showcase/v1.2/butterfly-valve/manifest.json)
  - `159` khung (`52 + 53 + 54`) ở `1080 × 1920`, `24 fps`, `6,625 s`, khớp `15/15` từ phụ đề (`0` unmatched), tổng thời gian dựng mới `70,956 s`.
- **Bản cập nhật `butterfly-valve-11`** (hạt nước ẩn ở shot 1–2, hiện từ shot 3):
  [Video](../../showcase/v1.2/butterfly-valve-compatibility/final.mp4) · [Thumbnail](../../showcase/v1.2/butterfly-valve-compatibility/thumbnail.jpg) · [QA Contact](../../showcase/v1.2/butterfly-valve-compatibility/qa_contact.jpg) · [Manifest](../../showcase/v1.2/butterfly-valve-compatibility/manifest.json)
  - `159` khung (`52 + 53 + 54`), `6,625 s`, tổng thời gian `68,232 s`.

## Bảng kiểm chứng từng hạng mục

| Hạng mục | Bằng chứng & Số đo xác thực | Trạng thái |
|---|---|---|
| Phiên bản & môi trường (`doctor`, `validate`) | `.\oddlaw.cmd --version` trả `1.2.0`; `doctor` mã thoát `0`; cả `episode-v1.1.yaml` và `episode-v1.2.yaml` validate thành công. | **Đạt** |
| Kính trong suốt trong Three.js (`technical-look.jsx`) | `check_v1_2.py`: sau khi bỏ qua mesh bán trong suốt ở lượt depth/normal pre-pass, vùng cơ cấu phía sau tấm kính `guard` (`opacity: 0.24`) giữ được **`2.480` pixel đường viền & AO** so với tắt `look`. Xem [look-board.jpg](visual/look-board.jpg). | **Đạt** |
| Viền mặt cắt Blender & GLB (`blender_scene.py`, `make_housing.py`) | Đánh dấu biên thực mặt cắt CSG qua attribute `freestyle_edge` trong Blender 5.2 + hàn đỉnh GLB (`merge_vertices=True`) + cap dạng quad sạch trên `sectioned_housing.glb`. IoU mặt cắt động `section-motion.yaml` tăng lên **`96,79% – 98,60%`** ([comparison.jpg](visual/section-parity/comparison.jpg)); `blender / ao` tăng từ `719 → 926` pixel ([look-metrics.json](visual/look-metrics.json)). | **Đạt** |
| `visible`, `kind: arrow`, `kind: stream` | Vật thể `visible: false` tạo `0` pixel sai khác (`getbbox() is None`); `arrow` + `stream` đạt IoU Three.js ↔ Blender **`0,9425 – 0,9430`** trên 3 pha chuyển động. | **Đạt** |
| Preset `extends`, `theme`, `safe_zone`, `watermark`, `callouts` | `check_v1_2.py`: gộp preset, chống vòng lặp `extends`, ghi hash `preset.0` vào `manifest.json["inputs"]`, chặn chữ tràn `safe_zone`, dựng `watermark` chữ & PNG, và sửa chữ `callout` tái sử dụng **`100%` cache 3D** (`shot_cache_hit: true`). | **Đạt** |
| Căn phụ đề số 0–9999, ký hiệu & Unicode (`word_alignment.py`) | `count_matched_tokens` khớp `11/11` từ trên `"90°"`, `"180"`, `"360"`, `"100%"`, `"25"` và `5/5` từ tiếng Việt `"Đĩa van xoay 90 độ"`. | **Đạt** |
| Tương thích v1.0 & tốc độ Three.js | [benchmark-v1.2.json](benchmark-v1.2.json): khi bỏ `look`, toàn bộ 144 khung giữ `max_channel_delta: 1` so với `baseline-v1.0`; Three.js giảm từ `25,402 s` (`v1.0`) xuống `16,995 s` (`cold`) và **`9,602 s` (`warm`)**. | **Đạt** |
| Tái sử dụng cache khi sửa bìa (`check_cover_edit.py`) | [thumbnail-edit.json](thumbnail-edit.json): trúng cache `3/3` shot, ảnh bìa thay đổi, MP4 khớp từng byte (`video_bytes_identical: true`), hình giải mã, tiếng và phụ đề giống hệt trong `24,771 s`. | **Đạt** |
