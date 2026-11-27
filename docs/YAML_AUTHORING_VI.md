# Viết YAML cho một tập OddLaw 3D

Các ví dụ dưới dùng chế độ cơ sở với thời lượng và tư thế được chỉ định theo từng shot. **[Các trường mới trong v1.1](V1_1.md)** bổ sung phối cảnh, viền, AO, easing, mặt cắt di động, TTS tự tính thời lượng, cue âm thanh tương đối và kế thừa trạng thái. **[Bản v1.2](V1_2.md)** bổ sung kế thừa preset (`extends`), `theme`/`safe_zone`/`watermark`, `visible`, `arrow`, `stream`, `callouts` 3D và `captions: auto`.

Tập mẫu giải đáp câu hỏi “Vì sao van mở mà đĩa vẫn nằm trong ống?”. Nó dài 9 giây, đủ ngắn để thử đổi vật liệu, vị trí camera hoặc giọng và thấy ngay tác dụng. Khi làm tập đầu tiên, sao chép **cả thư mục** chứa YAML, model, giọng và hồ sơ nguồn. [Tập van bướm hoàn chỉnh](../examples/butterfly_valve/episode.yaml)

## 1. Chạy một tập rồi sửa đúng chỗ

Từ PowerShell, đứng tại thư mục playbook. Trên máy mới, dùng hướng dẫn cài đặt ở [README](../README.md).

```powershell
.\oddlaw.cmd doctor
.\oddlaw.cmd validate .\examples\butterfly_valve\episode.yaml
.\oddlaw.cmd render .\examples\butterfly_valve\episode.yaml --out .\build
```

Mỗi lần thành công, dòng cuối in đường dẫn một thư mục mới trong `build/<episode.id>/`. Mở **final.mp4** để xem toàn bộ, **thumbnail.jpg** để kiểm ảnh bìa và **manifest.json** để tra số khung, thời lượng, renderer của từng shot và hash của input/output. Tệp `episode.yaml` đi kèm là bản chụp công thức. Giữ thư mục tập gốc có đủ file được tham chiếu để chạy lại.

Để dựng tập mới, chép thư mục mẫu thành một thư mục riêng, đổi `episode.id`, rồi thay nội dung. Ví dụ bố trí:

```text
my-episode/
  episode.yaml
  references/mechanism.md       # câu cần chứng minh, nguồn và điều giản lược
  assets/housing.glb            # tùy tập
  assets/narration.wav          # tùy chế độ giọng
  assets/rotor-pass.mp4         # tùy shot dựng sẵn
```

Các đường dẫn trong YAML tính từ **thư mục chứa chính file YAML**. Dùng `/` cho nhất quán. Chép tài liệu và asset vào trong thư mục tập. Dẫn link web trong file nghiên cứu. Khi `references.file` chỉ vào PDF hoặc Markdown, engine kiểm tra file đó có thật và ghi hash. Người viết hoặc AI đã đọc tài liệu phải chuyển kết luận thành các bộ phận, câu thoại và chuyển động cụ thể trong YAML. Ô `brief` cũng là ngữ cảnh biên tập, còn hình ảnh đến từ `scene` và `shots`.

## 2. Chuyển ý tưởng thành cảnh quay

Hãy viết một câu hỏi, một câu trả lời và một phép thử bằng mắt vào hồ sơ nguồn. Với van bướm, câu trả lời là “trục xoay đĩa 90° để tạo lối đi hai bên”. Phép thử là “theo cả hai điểm nước từ bên trái qua bên phải, nhìn thấy chúng đi vòng hai mặt đĩa”. Sau đó điền bốn hàng sau trước khi viết YAML.

| Quyết định | Ví dụ van bướm | Trường điều khiển |
|---|---|---|
| Vật gì đứng yên để người xem định hướng? | Vỏ cắt bên gần, ghế van, hai đầu ống | `assets`, `scene.objects` |
| Bộ phận nào thực sự làm việc? Quay quanh đâu? | Trục thẳng đứng qua tâm đĩa, đĩa và tay van cùng quay | `group`, `parent`, `rotation`, `motion.end_rotation` |
| Có thể thấy nguyên nhân → chuyển động → kết quả vào những lúc nào? | Khung 0 đóng, 72 bắt đầu quay, 144 mở. Tổng 216 khung tại 24 fps | Thứ tự `shots`, `frames`, `overrides` |
| Chi tiết nào là minh họa? | Hai chấm xanh biểu thị đường nước. Hướng có ý nghĩa, khoảng cách giữa hai chấm được chọn cho dễ đọc | `references`, `reference_ids`, `caption` |

Với nội dung US/UK, viết câu thoại nghe tự nhiên trước, đọc thử thành tiếng rồi chuyển thành `spoken`. Một shot nên chứa một biến đổi mà người xem chỉ được bằng tay. Caption có thể lược từ đệm và dùng số dễ quét. Chẳng hạn, lời đọc “Turn the shaft ninety degrees” có thể hiện trên màn hình dưới dạng “Turn the shaft 90°”.

## 3. Một YAML tối thiểu có thể chạy

Lưu đoạn dưới thành `episode.yaml` trong một thư mục trống. Nó tạo một mẫu mặt cắt quay, video 2 giây và thumbnail, dùng thư viện cục bộ của engine. Khi cần bản có giọng, hồ sơ nguồn và phối hợp hai backend, xem [tập van](../examples/butterfly_valve/episode.yaml).

```yaml
version: 1
episode: {id: section-test, title: Inside a solid}
video: {width: 540, height: 960, fps: 24}
scene:
  background: "#102631"
  camera: {position: [3, 2, 5], target: [0, 0, 0], span: 4.8}
  materials:
    body: {color: "#658591", roughness: 0.58}
    face: {color: "#E7C178", roughness: 0.73}
  objects:
    - id: sample
      kind: cylinder
      material: body
      radius: 0.80
      height: 1.70
      cut: {axis: z, side: positive, at: 0.16, material: face}
shots:
  - id: turn
    backend: three
    frames: 48
    overrides:
      sample: {motion: {end_rotation: [0, 32, 0]}}
audio: {mode: silent}
thumbnail: {shot: turn, frame: 12, title: The cut face}
```

Thụt bằng hai dấu cách. Viết `"#102631"` trong dấu nháy vì YAML dùng `#` để mở chú thích. Đặt các nhãn có thể bị YAML hiểu là boolean, số hoặc chứa `: ` trong dấu nháy, ví dụ `label: "On"`. ID phân biệt hoa thường, dài 1–80 ký tự ASCII, bắt đầu bằng chữ hoặc số, theo sau có thể dùng `-` và `_`. Không lặp ID trong cùng danh mục hoặc lặp tên trường. Phiên bản này dùng `version: 1` là số nguyên. Engine báo lỗi nếu gặp khóa lạ.

## 4. Từ điển YAML v1

### Định dạng, nguồn và asset

| Trường | Giá trị và tác dụng |
|---|---|
| `episode.id`, `episode.title` | Bắt buộc. ID đi vào tên thư mục đầu ra. Title lưu trong manifest. Text trên ảnh bìa do `thumbnail.title` chọn riêng. |
| `episode.brief`, `audience`, `language` | Tùy chọn trong `episode`. Ghi câu hỏi, người xem và ngôn ngữ. Khi dùng giọng máy, mã phát âm nằm ở `audio.lang`. |
| `video.width`, `height`, `fps` | Bắt buộc. Hai kích thước là số nguyên chẵn từ 128 đến 8192, fps nguyên từ 1 đến 120. Đây là phạm vi cú pháp. Cấu hình thực tế còn phụ thuộc GPU, đĩa và độ nặng của cảnh. Dùng 1080×1920 cho video dọc hoặc 1920×1080 cho video ngang. |
| `references` | Tùy chọn, danh sách `{id, file, note?}`. Bên trong một shot, `reference_ids` liệt kê các ID liên quan. Với PDF nên ghi thêm trang/hình/tên chương trong `note` hoặc bảng claim. |
| `assets` | Tùy chọn, ánh xạ ID tới file. Dùng GLB cho `kind: glb`, video cho `backend: clip`, file tiếng cho `audio.mix`. Giọng thu sẵn nằm ở `audio.file` dưới dạng đường dẫn trực tiếp. |

### Scene và hướng nhìn

`scene` gồm `background`, `camera`, `materials`, `objects`. Hệ tọa độ dùng **Y hướng lên**. Đặt vật thể trọng tâm gần `[0,0,0]`, ghi một quy ước đơn vị trong tài liệu tập và dùng cùng quy ước cho khoảng cách, kích thước, đường hạt. Blender tự nhận chuyển hệ trục từ mô tả chung.

Camera trực giao cần `position`, `target` và `span`. **Span là chiều cao thế giới mà khung hình chứa**. Chiều ngang nhìn thấy bằng `span × width / height`. Ví dụ ở 9:16, span 7,1 chứa khoảng 3,99 đơn vị theo chiều ngang. Để phóng to, giảm span. Để đổi góc, dời position quanh target. Để đổi nơi khán giả nhìn, dời target. Các khóa `end_position`, `end_target`, `end_span` nội suy suốt shot. Đứng camera ra xa dọc đường nhìn giữ nguyên tỉ lệ vật trong phép chiếu trực giao. Giữ khoảng trống quanh chi tiết khi nhãn và phụ đề xuất hiện.

Mỗi vật liệu cần `color` dạng hex sRGB. `roughness`, `metalness`, `opacity` nhận số từ 0 đến 1. Dùng ít màu chức năng. Trong tập mẫu, màu đồng chỉ bộ phận vận hành, màu xanh nhạt chỉ nước, màu ngà chỉ bề dày vỏ bị cắt. Phôi có sơn, gioăng cao su và bề mặt cắt cần khác nhau về độ nhám hoặc độ sáng. Với nhựa bán trong, hãy thử cả hai backend tại cùng góc và pose để phát hiện lớp phía xa bị lẫn.

### Danh sách bộ phận

| `kind` | Hình và tham số chuyên biệt |
|---|---|
| `group` | Nút cha và pivot. Đặt group vào trục thật. Các chi tiết con dùng tọa độ địa phương tính từ group. |
| `box` | `size: [rộng, cao, sâu]`. Hộp có tâm tại gốc cục bộ. |
| `cylinder` | `radius`, `height`. Trục dọc theo Y cục bộ. Để mặt đĩa chắn ngang ống dẫn theo X, quay `[0,0,90]`. |
| `sphere` | `radius`. Phù hợp làm viên bi, điểm đánh dấu hoặc vật có dạng cầu. |
| `torus` | `radius` từ tâm tới tâm tiết diện và `minor_radius` của chính tiết diện. Vòng nằm trong mặt XZ, pháp tuyến vòng theo Y. |
| `tube` | `points` là ít nhất hai điểm phân biệt kế tiếp, `radius` là bán kính tiết diện. Đường tâm nối lần lượt các điểm bằng các đoạn thẳng. Thêm điểm tại đoạn cong. Để nhìn ống rỗng lộ thành dày, dùng GLB có mặt trong và ngoài. |
| `glb` | `asset` là ID trong registry. Dùng model tĩnh glTF 2.0 dạng GLB với mesh tam giác, texture PNG/JPEG nhúng và vật liệu PBR chuẩn. Bỏ trường `material` để giữ phân vật liệu gốc. Điền `material` sẽ phủ vật liệu đó lên các mesh của asset. |

Mỗi nút có `id`, `kind`. Ngoài kích thước riêng, có thể thêm `parent`, `position`, `rotation`, `scale`, `material`, `motion`. Các bộ ba theo thứ tự XYZ, `rotation` dùng **độ**, `scale` và kích thước phải dương. Giá trị mặc định cho vị trí và góc là 0, scale là 1. Khi cần quay quanh bản lề lệch tâm, tạo group tại mép bản lề rồi dịch hình con theo khoảng cách từ bản lề đến tâm vật. Đặt các nhóm cơ khí trong cây cha-con để vòi, giọt mới phát hoặc kim chỉ không trượt khỏi trục.

Đối với GLB, khai báo một nút thuận tiện nếu cả cụm cùng di chuyển. Muốn điều khiển độc lập hai chi tiết, xuất hai GLB có gốc lắp ráp thống nhất, rồi tạo hai ID. Với rig xương, morph, animation nhúng, Draco, meshopt, KTX hoặc texture liên kết ngoài, xuất lại mesh tĩnh cơ bản hoặc bake thành video dùng `clip`. Tệp STEP và dự án Blender có thể lưu cùng tập làm tài liệu gốc. Hãy xuất GLB hoặc clip trước khi nạp lên timeline.

### Mặt cắt và chuyển động

- **Mặt cắt.** `cut: {axis: z, side: positive, at: 0.16, material: face}` bỏ phần có Z địa phương lớn hơn 0,16, tạo nắp mặt cắt và gán vật liệu `face`. Hỗ trợ box, cylinder, sphere, torus. `at` phải nằm hẳn bên trong biên của mesh. Mặt phẳng gắn với vật và được tính trước khi quay, tịnh tiến, scale. Vỏ nhiều lớp hoặc mặt cắt tùy hình có thể dựng sẵn bằng công cụ Blender kèm theo. [Bộ công cụ xử lý GLB](../asset_lab/README.md)
- **Chuyển động.** Sử dụng `end_position`, `end_rotation`, `end_scale`, hoặc danh sách `path`. Đích là giá trị tuyệt đối trong hệ của cha. Mọi phép nội suy diễn ra từ đầu đến cuối shot. Mỗi góc Euler nội suy tuyến tính theo độ. Để quay trọn một vòng từ 0°, đặt giá trị cuối 360°. Với shot chỉ có một frame, chọn luôn tư thế cần chụp trong transform đầu.
- **Đường đi.** `path` cần ít nhất hai điểm. Nếu đã ghi `position`, điểm đầu của path phải trùng position. Chỉ dùng một trong `path` và `end_position`. Hạt chuyển động theo chiều dài đường gấp khúc, vì vậy có thể dùng đúng dãy điểm của đường ống làm trục chạy cho tracer. Để minh họa nhiều giai đoạn có nghỉ, chia thành nhiều shot rồi ghi rõ vị trí bàn giao.
- **Nguồn hình cố định giữa các shot.** Mỗi shot mới bắt đầu lại từ `scene`. Gán tư thế kết thúc của shot trước vào `overrides` của shot sau để giữ liên tục. Trong tập van, `rotating-assembly` kết thúc ở `[0,90,0]` tại shot hai nên shot ba mở đầu bằng `rotation: [0,90,0]`. Các override cho phép đổi position, rotation, scale, motion, material. Một block motion ghi trong override thay thế cả block motion gốc của vật đó.

### Shot, lời và nhãn

Mỗi shot cần `id`, `backend`, `frames`. Đặt theo thứ tự chiếu. Thời lượng là tổng frame chia fps. Nếu chuyển từ 24 lên 30 fps để giữ thời lượng vật lý, đổi 72 frame/3 giây thành 90, rồi điều chỉnh cả các mốc trong `thumbnail`, `audio.mix` và clip tham chiếu.

| Tùy chọn | Cách dùng |
|---|---|
| `backend: three` | Dựng hình bằng Three.js trong Remotion. Phù hợp các cảnh cần thay đổi nhiều lượt, hình học minh họa và tracer. |
| `backend: blender` | Dùng Blender EEVEE đọc cùng scene 3D. Hữu ích cho cảnh nhìn chất liệu, model và so hình với Three. Nhà sản xuất vẫn dùng Blender bên ngoài engine để dựng hình riêng khi cần. |
| `backend: clip` | Chỉ định `clip: assetId`, có thể thêm `start_frame` (từ 0). File phải đúng kích thước, fps cố định và còn đủ số khung từ mốc chọn. Dùng khi bảng vẽ chuyên biệt, rig hoặc mô phỏng đã bake. Nguồn âm của tập do block audio kiểm soát. |
| `camera`, `overrides` | Dùng ở shot Three/Blender. Camera được kế thừa từ scene và chỉ thay những khóa khai báo. Overrides tra theo object ID. |
| `label`, `caption` | Hai trường hiển thị suốt shot. Viết label ngắn như “Open” hoặc “Return path”. Nhãn đặt trong vùng trên, phụ đề trong vùng dưới. Chừa phần giữa cho vật thể. Khi caption quá dài, chia câu hoặc tách shot. |
| `spoken`, `reference_ids` | Với chế độ `tts`, giọng đọc theo shot lấy từ `spoken`. Với `file`, đây là bản chép lời do tác giả ghi. Có thể bỏ ở shot không lời. `reference_ids: [valve-principle]` liên kết shot với hồ sơ nguồn. |

Ví dụ dùng clip đã bake riêng. Chép `rotor-pass.mp4` vào `assets/`, khai báo `rotor-pass: assets/rotor-pass.mp4` trong registry. Nếu YAML ở 30 fps, đoạn sau dùng 60 frame từ frame 30 đến 89 của clip.

```yaml
  - id: flexing-seal
    backend: clip
    clip: rotor-pass
    start_frame: 30
    frames: 60
    caption: The seal bends under pressure.
```

### Giọng, âm thanh và thumbnail

| Cách làm | Cấu hình |
|---|---|
| Xem thử tắt tiếng | `audio: {mode: silent}` hoặc bỏ block audio. Bỏ các khóa `spoken` ở từng shot. Có thể thêm âm thanh riêng qua `mix`. |
| Dùng giọng thu/đã tạo | `audio: {mode: file, file: assets/narration.wav}`. File bắt đầu ở đầu timeline. Nếu ngắn, engine đệm im lặng cuối file. Nếu vượt thời lượng quá nửa frame, hãy cắt phần dư hoặc tăng số frame. Muốn có khoảng trống giữa shot, đặt khoảng trống ngay trong file. |
| Tạo giọng cục bộ theo shot | `audio: {mode: tts, voice: am_michael, lang: en-us, speed: 1.06}`. Ít nhất một shot cần `spoken`. Máy cần Kokoro, model và voicebank. Nếu câu vượt độ dài shot, engine báo lỗi. Rút câu hoặc tăng `frames` rồi nghe lại. `speed` trong khoảng 0,5–2. [Kokoro ONNX](https://github.com/thewh1teagle/kokoro-onnx) |
| Thêm nhạc và hiệu ứng | Chép file từ `library/sound` vào assets của tập. Khai báo nó trong registry, chọn frame bắt đầu **tính từ đầu toàn bộ video** và mức `gain_db` so với bản gốc. Nghe bằng loa điện thoại để cân với giọng. |
| Ảnh bìa | `thumbnail: {shot: quarter-turn, frame: 38, title: Why a quarter turn works}`. Frame tính từ **0 trong shot đó**. Engine lấy khung 3D/clip sạch và đặt dòng tiêu đề bìa riêng. Bìa JPEG cùng kích thước master. |

Ví dụ thêm một tiếng “tách” ở giây thứ ba của bản 24 fps. Hai khối bên dưới minh họa phần **gộp thêm** vào registry và audio hiện có.

```yaml
assets:
  latch: assets/tick.wav
audio:
  mode: file
  file: assets/narration.wav
  mix:
    - {asset: latch, start_frame: 72, gain_db: -10}
```

Với audio mix, mặc định `start_frame` và `gain_db` bằng 0. Chọn frame từ 0 tới tổng số frame trừ 1, gain từ −90 tới +12 dB. Phần dư của một hiệu ứng sau khi video kết thúc được cắt theo master. Ở chế độ giọng file, sửa `spoken` chỉ thay bản chép lời. Muốn nghe thay đổi, cập nhật WAV hoặc chuyển sang `tts`.

**Chọn cách hiển thị phụ đề.** Đơn giản nhất, điền `shots[].caption` để giữ một câu suốt shot. Để làm chữ sáng theo đúng từ đang đọc, thêm **`captions: auto-en` ở cấp gốc** và điền nguyên văn tiếng Anh vào `spoken` của các shot có thoại. Cả `audio.mode: file` và `tts` đều dùng được. Engine căn theo giọng sạch trước khi trộn nhạc, chia cụm ngắn và giữ nhãn bộ phận trong lúc đổi cụm chữ. Mỗi lần xuất tạo `captions.json` mới cùng master. Trong bảng `alignment`, kiểm `unmatched_tokens_review` để nghe lại những từ có mốc cần nội suy. Căn tự động dùng model tiếng Anh. Với ngôn ngữ khác có thể đưa mốc từ đã duyệt vào theo ví dụ dưới.

Để chỉnh tay hoặc dùng lại JSON `chunks` của OddLaw Studio, sao chép tệp vào thư mục tập, bỏ dòng `captions: auto-en` và khai báo asset như sau. Nếu chọn track này, chữ trên video đi theo track, còn `label` vẫn hiển thị suốt shot. [Ví dụ JSON đã căn cho van bướm](../examples/butterfly_valve/assets/aligned_words.json)

```yaml
assets:
  housing: assets/sectioned_housing.glb
  words: assets/aligned_words.json
captions_asset: words
```

JSON chứa `chunks[]`, mỗi cụm có `start`, `end`, `text` và danh sách `words[]` gồm `word`, `start`, `end`. Thời gian tính bằng **giây từ đầu tập**. Các cụm xếp tăng dần và nằm trong thời lượng video. Giữ transcript đúng với bản ghi thực tế. Có thể chạy riêng bước căn âm trước khi render hình bằng `.\.venv\Scripts\python.exe asset_lab/align_narration.py examples/butterfly_valve/episode.yaml my-words.json`.

## 5. Kiểm đồ họa và sửa một lượt có mục tiêu

1. **Khóa nguồn và hình.** Tập mẫu có mã dựng vỏ bằng Blender, GLB đã xuất và một hồ sơ kể rõ cái gì được giản lược. Khi muốn thay model, mở ảnh tham chiếu bên cạnh outline và so đường bao, tâm trục, kích cỡ tương đối và vị trí mối nối. [Nguồn dựng vỏ](../examples/butterfly_valve/assets/make_housing.py) · [Hồ sơ cơ chế](../examples/butterfly_valve/references/mechanism.md)
2. **Render nháp.** Với tập toàn 3D, có thể đặt kích thước xuống 540×960, giữ cùng tỉ lệ, fps và số frame để kiểm nhịp. Tập có `clip` cần bản clip proxy khớp kích thước này. Đổi lại kích thước bàn giao trước khi xuất master.
3. **So hai renderer cùng một pose.** Chọn cùng shot trong `quality/compare_backends.py`. Ví dụ dưới dùng Python của môi trường v1. Công cụ lấy tối đa ba trạng thái đầu, giữa và cuối shot, dựng chúng bằng cả hai backend rồi xuất ảnh song song cùng độ chồng khít silhouette. Xem cả ảnh vì phép đo silhouette có thể bỏ sót vật nằm bên trong. Chọn tên thư mục đầu ra mới.

   ```powershell
   .\.venv\Scripts\python.exe .\quality\compare_backends.py .\examples\butterfly_valve\episode.yaml quarter-turn --out .\checks\valve-v1
   ```

4. **Xem một lần ở chiều rộng khoảng 360 px.** Tắt tiếng, chỉ vào chi tiết đang chuyển động, lần đường nước qua van. Bật tiếng và đối chiếu ngay khoảnh khắc đọc “turn”. Nghe có ngắt âm sai không. Khi tua qua điểm cắt, kiểm tay vặn, bề dày thành và góc máy có nhảy hay không. Đọc ảnh bìa độc lập để xem câu hỏi và cơ cấu có cùng xuất hiện.
5. **Giữ kết quả truy nguyên được.** Chọn video và ảnh từ cùng thư mục run. Trong phản hồi cho AI, nêu shot, frame, lỗi thấy, giá trị cần giữ và điều kiện xem lại. Ví dụ “shot open, frame 36. Điểm trước lướt xuyên trục. Giữ hướng máy và kích thước đĩa. Dời Z của điểm và toàn bộ đường đi để luôn cách bán kính trục”. Kiểm lại đầu, giữa, cuối của shot sau sửa.

### Chẩn đoán nhanh

| Biểu hiện | Sửa ở đâu |
|---|---|
| Không thấy mặt trong dù đã ghi lời “cutaway” | Dùng `cut` cho primitive hoặc model GLB có thành và nội thất đã cắt. Kiểm hướng máy đang nhìn vào phía bỏ đi của vật. |
| Đĩa hoặc kim bật về vị trí cũ ngay sau cú cắt | Chép transform cuối của shot trước vào `overrides` đầu shot sau. Kiểm cả parent và camera. |
| Đổi renderer làm vật quay nghiêng hẳn | So đúng shot và so pivot model. Xuất GLB với chuẩn Y-up, tránh tự đổi trục lần thứ hai ở YAML. |
| Tài liệu có trong máy nhưng validator báo thiếu | Đưa bản dùng cho tập vào bên trong thư mục tập và sửa đường dẫn trong YAML. |
| File có tiếng nhưng video ghép từ clip lại thiếu tiếng | Tách giọng/âm thanh cần giữ thành file. Căn lại theo timeline và khai báo `audio.file` hoặc `audio.mix`. |
| Không vừa chữ hoặc nhãn che cơ chế | Rút câu, đặt mỗi trạng thái một nhãn, hoặc sửa target/span để nhường khoảng trống. Kiểm lại cả bìa. |
| Vỏ kính làm chi tiết bên trong biến mất | Đổi sang mặt cắt có nắp hoặc bỏ bớt lớp trong suốt. So vật liệu ở đúng góc xem cuối cùng. |
| Kết quả đúng thông số nhưng kể sai nguyên lý | Sửa hồ sơ nguồn, trục, đường đi, lời hoặc cửa vào/ra. Chạy lại cả video và xem lại ở kích thước điện thoại. |

Với tập mới ngoài cơ khí, hãy thay đúng loại bằng chứng. Hình học cần giữ bất biến về độ dài, diện tích hay góc. Thiên văn cần ghi rõ thang khoảng cách và thời gian. Chất lỏng cần phân biệt dấu chỉ đường đi với mô phỏng định lượng. Các quyết định này thuộc hồ sơ từng tập và người duyệt nội dung. [Căn cứ nghiên cứu và định hướng mỹ thuật](RESEARCH_AND_ART_DIRECTION.md)
