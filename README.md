# Chấm bài CV11

Công cụ chấm bài chạy trên máy cho các bộ dữ liệu văn bia Hán Nôm của CV11. Bạn đặt bài nộp của mỗi nhóm vào một thư mục, mở trang web, rồi chấm mọi nhóm theo cùng một cách:

- xem ảnh thác bản cùng các khung chữ;
- đặt nhãn cạnh kết quả OCR máy;
- xem Hán Nôm gióng hàng với Phiên âm;
- chạy kiểm tra cấu trúc tự động;
- so sánh số liệu giữa các nhóm.

Kết quả chấm của mỗi nhóm được lưu riêng. Cờ, ghi chú và điểm bạn cho nhóm nào thì nằm trong thư mục của nhóm đó, dưới dạng file có thể mở, gửi đi hoặc lưu trữ.

---

## Mục lục

- [Chạy nhanh](#chạy-nhanh)
- [Trang làm được gì](#trang-làm-được-gì)
- [Thêm nhóm mới](#thêm-nhóm-mới)
- [Chấm điểm và nơi lưu kết quả](#chấm-điểm-và-nơi-lưu-kết-quả)
- [Cách tính các chỉ số](#cách-tính-các-chỉ-số)
- [Cấu trúc thư mục](#cấu-trúc-thư-mục)
- [Xử lý sự cố](#xử-lý-sự-cố)

---

## Chạy nhanh

**Cần có:** Python 3.9 trở lên và một trình duyệt hiện đại. Không cần cài thêm gì, vì mọi thứ chỉ dùng thư viện chuẩn của Python.

Tại thư mục dự án, chạy:

```bash
python3 review-site/serve.py
```

Trang sẽ tự mở ở **http://localhost:8765**. Giữ cửa sổ Terminal chạy trong lúc chấm. Nhấn `Ctrl+C` để dừng.

| Tùy chọn | Tác dụng |
|---|---|
| `--port 9000` | Dùng cổng khác |
| `--no-open` | Không tự mở trình duyệt |

> Phải mở trang qua máy chủ, không mở bằng cách bấm đúp vào `index.html`. Máy chủ là phần đọc bài nộp và ghi kết quả chấm xuống ổ đĩa.

---

## Trang làm được gì

### Chọn nhóm

Đầu thanh bên là ô **Nhóm đang chấm**, liệt kê mọi thư mục trong `review-data/`. Chọn một nhóm thì trang tải bài nộp và kết quả bạn đã chấm trước đó cho nhóm này.

Bên dưới là hai nút **Dataset 1** và **Dataset 2** để chuyển phần chấm. Nếu nhóm không nộp phần nào thì nút của phần đó bị làm mờ.

### Dataset 1: OCR thác bản

Mỗi đơn vị chấm là một mặt bia. Nếu nhóm để nhiều ảnh chung một thư mục thì mỗi ảnh là một đơn vị.

**Tab Mẫu OCR** hiển thị các bbox từ `det_gt.txt` trên ảnh gốc và record tương ứng với mỗi ảnh cắt. Bấm khung hoặc record để chỉ hiện bbox đang chọn. Dùng **Phóng khung** để xem kỹ. Bấm lại khung, bấm vùng trống, chọn **Bỏ chọn** hoặc nhấn `Esc` để hiện lại tất cả bbox.

- **Ảnh không đạt.** Tick ô ngay trên ảnh gốc để đánh dấu toàn bộ ảnh đang mở. Mỗi ảnh trong đơn vị có kết quả riêng.
- **BBox.** Chọn **Đạt** hoặc **Không đạt** bên cạnh mỗi patch, hoặc bấm trực tiếp vào khung trên ảnh để chấm. BBox mặc định là **Đạt**. Chọn **Đạt** hoặc bấm lại **Không đạt** để bỏ dấu lỗi. Bbox không đạt có thể kèm lý do.
- **Nhãn và OCR thô.** Hai dòng dưới ảnh cắt hiển thị trực tiếp giá trị Excel. Nhãn lấy từ `SinomChar`, OCR thô lấy từ `OCR`. Chữ đỏ là phần OCR sai hoặc thừa, chữ xanh là phần OCR thiếu so với nhãn.
- **Ghi chú.** Nhập nhận xét ngay dưới mỗi record. Trang tự lưu theo mã patch.

**Tổng quan nhóm** và **Xuất CSV** liệt kê các ảnh, bbox và record đã gắn cờ. Các kết luận được lưu tự động theo nhóm.

**Tab Kiểm tra tự động** dùng `rec_gt.txt` và `det_gt.txt` để kiểm tra tính nhất quán của các file xuất:

- mỗi box có đúng một patch, và số lượng khớp với file xlsx;
- mọi file ảnh và file patch được nhắc tới đều tồn tại;
- patch cao không quá 96 px;
- không có nhãn rỗng;
- `rec_gt.txt` khớp với `det_gt.txt` và với file xlsx;
- tỉ lệ chữ OCR máy nhận đúng so với nhãn (chỉ để tham khảo).

### Dataset 2: Hán Nôm, Phiên âm, Dịch nghĩa

Mỗi văn bản có các tab dưới đây. Tab nào chỉ hiện khi nhóm có nộp dữ liệu cho tab đó.

| Tab | Nội dung |
|---|---|
| **Gióng hàng âm** | Hán Nôm và Phiên âm gióng hàng theo từng câu, giữ nguyên màu trong file `*_dich_am_parallel_color.xlsx` của nhóm: đỏ là lệch chưa giải quyết, xanh là khớp nhờ chữ tương đồng. Di chuột lên một chữ để thấy âm tiết ở cùng vị trí. |
| **Câu song song** | Hán, Phiên âm và Dịch nghĩa của từng câu đặt cạnh nhau, gắn nhãn *Có lệch*, *Tương đồng* hoặc *Khớp hoàn toàn*. |
| **Văn bản** | Toàn văn Hán, Phiên âm và Dịch nghĩa. |
| **Ghi chú** | File `notes.xlsx` của nhóm. |
| **Kiểm tra tự động** | Kiểm tra số câu giữa các nguồn có khớp nhau, hậu tố ID có bằng số chữ, mỗi câu có số chữ Hán bằng số âm tiết, không có ô trống, file tô màu khớp `statistic.json`, `fallback_count = 0`, và độ khớp âm tiết tổng thể. |

### Tổng quan nhóm

Nút **Tổng quan nhóm** mở trang tóm tắt của nhóm đang chọn, gồm:

- các con số tổng;
- mọi mẫu bạn đã gắn cờ (bấm vào để nhảy tới mẫu đó);
- biểu đồ theo từng đơn vị, thấp nhất xếp trên cùng;
- ô điểm và ô nhận xét;
- liên kết tới `Report.pdf` của nhóm.

### So sánh các nhóm

Nút **So sánh nhóm** đặt mọi nhóm lên cùng một trang. Mỗi chỉ số có một thang đo chung, mỗi nhóm là một chấm trên thang. Nhìn vị trí các chấm là so được các nhóm với nhau.

- **OCR thô khớp nhãn Excel** (Dataset 1): so sánh cột OCR và cột nhãn theo mã patch.
- **Khớp âm tiết** (Dataset 2): độ khớp âm tiết giữa Hán Nôm và Phiên âm, lấy từ `statistic.json`.
- **Câu đủ âm tiết** (Dataset 2): tỉ lệ câu có số chữ Hán bằng số âm tiết.
- Điểm bạn đã cho từng Dataset và số mẫu đã gắn cờ.

Dưới tên mỗi nhóm có các dòng cảnh báo ngắn khi có vấn đề, ví dụ thiếu nhãn Excel, có ô nhãn trống, thiếu `statistic.json`, hoặc có câu bị trống ô. Bấm vào một nhóm để mở bài của nhóm đó.

### Phím tắt

| Phím | Tác dụng |
|---|---|
| `↑` `↓` | Đơn vị trước hoặc sau trong danh sách |
| `J` `K` | Dòng sau hoặc trước trong tab đang mở |
| `F` | Mở ô ghi chú ở Dataset 1 hoặc gắn/bỏ cờ ở Dataset 2 |
| `1` đến `6` | Chuyển tab |
| `[` | Ẩn hoặc hiện thanh bên |
| `Esc` | Bỏ chọn, hoặc thoát khỏi ô nhập |

---

## Thêm nhóm mới

1. Đặt thư mục bài nộp của nhóm vào `review-data/`. File `.zip` cũng được: trang sẽ giải nén ra một thư mục cùng tên.
2. Tải lại trang. Nhóm mới xuất hiện trong ô **Nhóm đang chấm** và trên trang **So sánh nhóm**.

Không cần khởi động lại máy chủ hay chạy thêm lệnh nào.

```
review-data/
├── CV11_Nhom1_maSV/
├── CV11_Nhom3_maSV/
├── CV11_Nhom4_maSV/
└── CV11_Nhom5_.../          ← thả vào đây
```

**Tên thư mục.** Danh sách nhóm hiển thị nguyên tên thư mục. Trên trang so sánh, phần `Nhom<số>` được hiển thị thành "Nhóm <số>", và các mã số sinh viên 8 chữ số được liệt kê bên dưới. Đặt tên theo quy ước của môn (`CV11_Nhom5_<mã SV>`) sẽ cho hiển thị rõ nhất.

**Cấu trúc bên trong không quan trọng.** Mỗi nhóm sắp xếp file một kiểu, nên trang tự tìm file ở bất kỳ đâu trong thư mục nhóm. Trang nhận ra các file sau:

| Phần | File được nhận ra |
|---|---|
| Dataset 1 | Mỗi cặp `det_gt.txt` + `rec_gt.txt` (định dạng PaddleOCR), cùng ảnh và patch mà chúng trỏ tới. Excel cung cấp OCR thô từ cột `OCR` và nhãn từ `SinomChar`, ghép theo `Patch ID`/`ID`. Các bảng cũ dùng `SinoNom OCR` cho OCR thô và `SinoNom Book` hoặc `Book` cho nhãn. |
| Dataset 2, gióng hàng | `*_dich_am_parallel_color.xlsx` (hoặc `*_dich_am_parallel.tsv`), kèm `statistic.json`, `notes.xlsx` và `*_dich_nghia_parallel.tsv` trong cùng thư mục. |
| Dataset 2, bảng câu | File xlsx có các cột Hán, Phiên âm, Dịch nghĩa. Câu được chia theo văn bản dựa vào cột `van_ban`, ID dạng `VB.<mã>.<n>.<m>`, hoặc dòng tiêu đề như `Bia_20367`. Trang cũng đọc file `.jsonl` có các trường `han`, `phien_am`, `dich_nghia`. |
| Dataset 2, văn bản | File `.txt` mà tên file hoặc tên thư mục cho biết loại văn bản, ví dụ `Text/Han/61.txt`, `van_ban_sach/Chu_Han/<mã>.txt` hoặc `Bia_99/Han.txt`. |
| Báo cáo của nhóm | Mọi file `.pdf` trong thư mục nhóm. |

File `.zip` nằm trong thư mục nhóm được giải nén một lần, ngay cạnh file zip. Trang bỏ qua các thư mục tên `review-site`, `__MACOSX` và các file ẩn.

**Nhóm sửa bài nộp?** Chỉ cần tải lại trang. Máy chủ nhận ra file của nhóm đã thay đổi và đọc lại. Dữ liệu đã đọc được lưu đệm (cache) trong `review-site/.cache/`, nên lần đầu mở một nhóm mất vài giây, các lần sau mở ngay.

---

## Chấm điểm và nơi lưu kết quả

### Cách chấm

| Mức | Cách làm |
|---|---|
| **Từng mẫu** (patch, câu gióng âm, câu song song) | Bấm **Gắn cờ** (hoặc nhấn `F`), rồi mô tả lỗi trong ô hiện ra: sai chữ nào, nên sửa thành gì. |
| **Cả một Dataset của nhóm** | Ở trang **Tổng quan nhóm**, nhập **Điểm** và **Nhận xét** cho Dataset 1 và Dataset 2. |

### Kết quả được lưu ở đâu

Trang tự lưu. Sau mỗi thay đổi một chút, trang ghi kết quả chấm của nhóm đang chọn vào thư mục riêng của nhóm. Thanh bên báo lại bằng dòng *Đã lưu HH:MM vào review-results/<nhóm>/*.

```
review-results/
└── CV11_Nhom3_maSV/
    ├── cham_bai.json   ← toàn bộ trạng thái chấm; trang đọc lại file này khi bạn mở lại nhóm
    ├── bao_cao.md      ← báo cáo dễ đọc: điểm, nhận xét và bảng mẫu gắn cờ cho từng Dataset
    └── co_loi.csv      ← danh sách mẫu gắn cờ, mở được bằng Excel (dataset, đơn vị, loại, mã mẫu, nội dung, ghi lỗi)
```

Ví dụ `bao_cao.md`:

```markdown
# Báo cáo chấm bài: CV11_Nhom3_...

## Dataset 1 · OCR
- Điểm: **8**
- Nhận xét: Nhãn tốt, vài chữ dị thể cần thống nhất
- Số mẫu gắn cờ: 1 ở 1 đơn vị

| Đơn vị   | Loại      | Mã mẫu       | Nội dung | Ghi lỗi    |
|----------|-----------|--------------|----------|------------|
| 02329-21 | Patch OCR | 02329-21.000 | 記碑佛后  | sai chữ 后 |
```

Các nhóm không bao giờ dùng chung file. Chấm nhóm này không thể làm thay đổi kết quả của nhóm khác.

### Dự phòng và chia sẻ

- **Mất kết nối máy chủ?** Trang giữ tạm thay đổi trong trình duyệt và báo bằng chữ đỏ ở thanh bên. Khi máy chủ chạy lại, thay đổi tiếp theo của bạn sẽ ghi tất cả vào `review-results/`.
- **Sao lưu** tải kết quả chấm của nhóm đang chọn về dưới dạng file JSON. **Khôi phục từ tệp sao lưu** nạp lại file đó vào nhóm đang chọn. Dùng hai nút này để chuyển kết quả chấm giữa các máy hoặc giữa những người chấm.
- **Xuất CSV** tải danh sách mẫu gắn cờ của nhóm đang chọn, gồm cả hai Dataset.

---

## Cách tính các chỉ số

| Chỉ số | Cách tính |
|---|---|
| **OCR khớp nhãn (theo chữ)** | Số chữ chung giữa cột OCR và cột nhãn Excel, chia cho tổng số chữ của nhãn ở các patch có cả hai nguồn. "Số chữ chung" là độ dài dãy con chung dài nhất (LCS) của hai chuỗi. Phép tính bỏ qua `MASK` và các patch không có chữ trong ô nhãn. |
| **Patch khớp hoàn toàn** | Tỉ lệ patch được đối chiếu có OCR khớp toàn bộ chữ trong nhãn Excel. |
| **Khớp âm tiết** | Tổng `match_count` chia tổng `alignment_positions` trong các file `statistic.json` của nhóm, gồm khớp trực tiếp và khớp nhờ chữ tương đồng. Chỉ có khi nhóm nộp các file này. |
| **Câu đủ âm tiết** | Tỉ lệ câu có số chữ Hán bằng số âm tiết Phiên âm. Dùng các dòng gióng âm nếu có, nếu không thì dùng bảng câu. Tính được cho mọi nhóm, nhưng không kiểm tra từng âm tiết có ứng đúng với chữ Hán hay không. |

Mỗi nhóm tách câu một kiểu. Ví dụ, một cặp câu có thể gồm vài câu Phiên âm. Vì vậy nên đọc các con số cùng với việc xem mẫu.

---

## Cấu trúc thư mục

```
ChamBaiChiVanAnh/
├── README.md
├── review-data/           ← mỗi nhóm một thư mục (bài nộp)
├── review-results/        ← kết quả chấm, mỗi nhóm một thư mục (tự tạo)
└── review-site/
    ├── serve.py           ← máy chủ cục bộ: liệt kê nhóm, phục vụ file, lưu kết quả chấm
    ├── build_data.py      ← đọc bài nộp thành dữ liệu cho trang
    ├── index.html         ← trang chấm bài
    └── .cache/            ← dữ liệu đệm theo nhóm (xóa đi cũng không sao)
```

Để xem trang đọc bài nộp của một nhóm ra sao mà không cần mở trang, chạy:

```bash
python3 review-site/build_data.py review-data/<thư mục nhóm>
```

---

## Xử lý sự cố

| Hiện tượng | Cách xử lý |
|---|---|
| *Trang cần chạy qua máy chủ cục bộ* | Chạy `python3 review-site/serve.py` rồi mở http://localhost:8765, không mở trực tiếp file HTML. |
| *Chưa có nhóm nào* | Đặt ít nhất một thư mục nhóm vào `review-data/` rồi tải lại trang. |
| `Address already in use` | Máy chủ đang chạy rồi, hoặc cổng đã bị chiếm. Dùng `--port 9000`. |
| Nhóm thiếu Dataset 1 hoặc 2 | Trang không tìm thấy các file liệt kê ở mục [Thêm nhóm mới](#thêm-nhóm-mới). Chạy `build_data.py` cho nhóm đó để xem trang tìm được gì, và kiểm tra tên file có theo quy ước của môn không. |
| Ảnh không hiện | Đường dẫn trong `det_gt.txt`/`rec_gt.txt` trỏ tới file không tồn tại. Mục kiểm tra **Đủ file ảnh và file patch được nhắc tới** liệt kê các file đó. |
| Dòng đỏ *Chưa lưu được lên máy chủ* | Máy chủ đã dừng. Chạy lại máy chủ: thay đổi vẫn được giữ trong trình duyệt và sẽ được lưu ở lần sửa tiếp theo. |
| Số liệu chưa cập nhật sau khi sửa bài nộp | Tải lại trang. Nếu vẫn chưa được, xóa thư mục `review-site/.cache/` rồi tải lại. |
