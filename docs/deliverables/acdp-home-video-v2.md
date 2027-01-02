# ACDP • Kịch bản video hướng dẫn toàn bộ hành trình người dùng

**Bản 2 · 02:08 · 32 cảnh · 1920 × 1080 · 30 fps**  
[Chạy thử theo thời gian](acdp-home-video-v2-visual-dossier.html) · [Phụ đề tiếng Việt](acdp-home-video-v2.vi.vtt)

Một sinh viên tìm cuộc thi, hỏi về điều kiện, ứng tuyển vào đội và nhận hồ sơ đội. Ở đoạn giữa, người xem chuyển sang vai trưởng đội để biết yêu cầu của mình được xử lý ra sao. Trang đội ở cuối phim là kết quả của cả hai hướng thao tác.

## Bản dựng cục bộ

[Video MP4](../../apps/web/public/tutorial/acdp-v2.mp4) · [Phụ đề WebVTT](../../apps/web/public/tutorial/acdp-v2.vi.vtt) · [Trình phát](../../apps/web/components/home/HomeTutorial.tsx)

Bản dựng dài 128 giây, gồm 3.840 khung hình, dung lượng 10.221.605 byte. Giọng đọc Microsoft Hoài My, nhạc nền Sound. Video ghép 32 ảnh chụp giao diện thật của ứng dụng cục bộ với con trỏ và vùng sáng chuyển động. Mỗi cảnh kéo dài bốn giây. Đây là nhịp dựng theo kịch bản, chưa đo mức tăng tốc trên một bản ghi liên tục.

Tài khoản, đội Green Route và hội thoại trong phim là ví dụ cục bộ. Cảnh 16 minh họa thông tin 4–5 thành viên theo [trang GEFE của ban tổ chức](https://humanlog.innoex.vn/). Không gửi yêu cầu tham gia, tạo đội, sửa hồ sơ hoặc dùng hạn mức AI của người dùng. Không có thao tác ghi dữ liệu trên máy chủ thật. Kịch bản chi tiết bên dưới lưu cả các thao tác dự kiến. Bản phim thể hiện trạng thái giao diện, không quay trọn từng thao tác nhập, gửi hay xác nhận.

Bản web có tám mốc chương, phụ đề mặc định và hai liên kết tải riêng. Chrome ở 375, 768 và 1280 px đã phát video từ chương Trợ lý, nhận 32 đoạn phụ đề liên tục, đóng bằng Esc và trả tiêu điểm. TypeScript và Next.js build đạt. Chưa phát hành lên website công khai.

## 1. Chỉ đạo dựng

- Giữ toàn bộ vùng trang web trong khung 16:9 từ đầu đến cuối, không dùng khung trình duyệt, thanh thương hiệu, dải tiêu đề hay chuyển động camera. Cố định viewport 1536 × 864 và tỉ lệ điểm ảnh 1,25. Quay khung hình thật ở 100% thu phóng, cuộn dọc tự nhiên. Trình phát có nút toàn màn hình do người xem chủ động bật.
- Dựng một thao tác cũ 6 giây thành 4 giây. Tăng tốc đoạn di chuột, nhập và cuộn lên 1,5×, cắt chờ mạng. Giữ tốc độ giọng 1×. So với 58 giây cho 12 cảnh cũ, tổng thời lượng tăng vì phạm vi rộng hơn. Không áp 1,5× cho cả phim đã phối âm.
- Nhịp mẫu mỗi cảnh gồm 0–0,5 giây nhận diện trang, 0,5–1,5 giây di chuột, 1,5–2,5 giây bấm hoặc nhập, 2,5–4 giây giữ kết quả. Với biểu mẫu dài, cắt nối giữa các trạng thái đã điền thay vì lướt nhanh qua mọi trường.
- Lớp tối xanh đen 26% quanh vùng chọn, viền xanh lam 4 px và nét trắng 2 px, đệm 10 px. Vòng click 300 ms, chuyển viền 180 ms. Chỉ một điểm sáng mỗi nhịp. Với màn hình dày chữ, thêm nhãn 2–5 từ sát đích, không đè mục tiêu. Đổi vị trí phụ đề khi che nút.
- Chuẩn bị giao diện quay riêng bằng cấu hình cục bộ. Chỉ lấy bản ghi chính thức. Ẩn các hàng, chip, huy hiệu, bộ chuyển nguồn và chú thích ngoài phạm vi trên trang chủ, danh sách, thống kê, kết quả tìm nhanh và chân trang. Rà soát cả khung chuyển tiếp. Không đổi dữ liệu, số liệu hay quyền trên website thật.

## 2. Kịch bản từng cảnh

Mỗi hàng tương ứng một câu đọc và một đoạn phụ đề. Lời đọc là phần duy nhất đưa vào giọng nữ. Thông tin chỉ đạo hình ảnh dành cho người dựng.

### 00:00 • Mở đầu

**01 · 00:00–00:04 · Từ cuộc thi đến đội thi**

> Bạn đã tìm được cuộc thi ưng ý, nhưng còn thiếu đồng đội?

- **Thao tác** — Trang chủ → thẻ cuộc thi → trang đội. Ba cú cắt 1,2 / 1,2 / 1,6 giây.
- **Điểm nhấn** — Viền quanh tên cuộc thi, rồi số thành viên. Hiện “Giọng đọc do AI tạo”.

### 00:04 • Tài khoản

**02 · 00:04–00:08 · Đăng ký hoặc đăng nhập**

> Đăng nhập vào ACDP, hoặc chọn Đăng ký nếu bạn chưa có tài khoản.

- **Thao tác** — /login → đổi tab Đăng ký → trở về Đăng nhập. Cắt thẳng sang phiên đã xác thực. Đăng ký gồm họ tên, mã sinh viên nếu có, email và mật khẩu.
- **Điểm nhấn** — Hai tab → menu tài khoản. Không ghi thao tác nhập mật khẩu.

**03 · 00:08–00:12 · Tạo Mini-CV**

> Mở Hồ sơ Mini-CV trong menu tài khoản và điền thông tin học tập.

- **Thao tác** — Menu → Hồ sơ Mini-CV → đơn vị, chuyên ngành, năm học.
- **Điểm nhấn** — Từng cụm trường sáng theo thứ tự nhập. Dùng danh tính hư cấu.

**04 · 00:12–00:16 · Kỹ năng và vai trò**

> Thêm kỹ năng, chọn vai trò và bật trạng thái sẵn sàng ghép đội.

- **Thao tác** — Nhập SQL → Enter → chọn vai trò tương ứng → đánh dấu sẵn sàng.
- **Điểm nhấn** — Thẻ SQL → vai trò → dấu chọn.

**05 · 00:16–00:20 · Hồ sơ năng lực**

> Đính kèm CV, thêm liên kết dự án rồi lưu hồ sơ.

- **Thao tác** — Cuộn xuống phần CV. Chọn PDF mẫu, điền GitHub, LinkedIn, giới thiệu và thành tích ở trạng thái đã chuẩn bị.
- **Điểm nhấn** — Ô CV → Lưu hồ sơ Mini-CV. Không để lộ đường dẫn riêng. Cho thấy nút xem và xóa PDF ở trạng thái đã tải.

**06 · 00:20–00:24 · Chia sẻ hồ sơ**

> Kiểm tra mức độ hoàn thiện rồi sao chép tóm tắt để giới thiệu mình.

- **Thao tác** — Cắt đến đầu trang sau khi lưu. Bấm Sao chép tóm tắt hồ sơ trên tài khoản quay.
- **Điểm nhấn** — Mức độ hoàn thiện → nút đổi sang trạng thái đã sao chép.

### 00:24 • Khám phá

**07 · 00:24–00:28 · Tìm nhanh**

> Nhấn Ctrl K để tìm cuộc thi hoặc mở nhanh một tính năng.

- **Thao tác** — Trang chủ → Ctrl+K → gõ tên cuộc thi đã chọn → Esc.
- **Điểm nhấn** — Con trỏ ở ô tìm, sau đó vệt sáng trên một kết quả.

**08 · 00:28–00:32 · Tìm theo nhu cầu**

> Chọn Đang mở đăng ký hoặc tìm theo lĩnh vực bạn thích.

- **Thao tác** — Trang chủ → gợi ý Đang mở đăng ký → danh sách.
- **Điểm nhấn** — Thẻ gợi ý → bộ lọc đang áp dụng.

**09 · 00:32–00:36 · Lọc và sắp xếp**

> Lọc theo lĩnh vực, hình thức, chi phí rồi sắp xếp kết quả.

- **Thao tác** — /competitions → chọn lĩnh vực, hình thức, miễn phí và thứ tự phù hợp. Chờ danh sách cập nhật. Chỉ nút xóa bộ lọc rồi chuyển trang nếu có.
- **Điểm nhấn** — Mỗi lần một ô. Kết ở số kết quả. Ẩn hàng ngoài kịch bản bằng CSS chỉ dùng khi quay.

**10 · 00:36–00:40 · Đọc thông tin dự thi**

> Mở một cuộc thi để xem hạn đăng ký và số thành viên mỗi đội.

- **Thao tác** — Chọn tên → /competitions/[key]. Giữ nguyên màn hình chi tiết.
- **Điểm nhấn** — Khoanh ngày hạn và quy mô đội trong cùng một đường viền.

**11 · 00:40–00:44 · Đọc đề bài**

> Xem đề bài, giải thưởng và lịch thi nếu ban tổ chức đã công bố.

- **Thao tác** — Cuộn dọc một lần qua đề bài, giải thưởng và lộ trình có dữ liệu.
- **Điểm nhấn** — Viền lần lượt ba tiêu đề. Nếu thiếu lịch, chỉ đường đến nguồn.

**12 · 00:44–00:48 · Lưu kèm ghi chú**

> Ghi việc cần làm rồi lưu cuộc thi để theo dõi.

- **Thao tác** — Nhập “Tìm thêm một bạn thiết kế” vào Ghi chú cá nhân / Kế hoạch lập đội → Lưu cuộc thi theo dõi.
- **Điểm nhấn** — Ghi chú → trạng thái đã lưu. Chỉ ghi trên tài khoản quay.

**13 · 00:48–00:52 · Mở lại danh sách**

> Vào Cuộc thi đã lưu để đọc ghi chú hoặc bỏ lưu.

- **Thao tác** — Biểu tượng dấu trang → /bookmarks → mở lại cuộc thi từ thẻ.
- **Điểm nhấn** — Ghi chú và nút bỏ lưu. Không gỡ mục đang dùng.

### 00:52 • Trợ lý AI

**14 · 00:52–00:56 · Hỏi đúng cuộc thi**

> Chọn Hỏi trợ lý ngay trong trang chi tiết để hỏi đúng cuộc thi.

- **Thao tác** — Bấm Hỏi trợ lý về thể lệ cuộc thi này → /copilot.
- **Điểm nhấn** — Tên cuộc thi trên trang trước nối sang cùng tên trong ô chọn.

**15 · 00:56–01:00 · Đặt câu hỏi**

> Ví dụ, mỗi đội được đăng ký tối đa bao nhiêu thành viên?

- **Thao tác** — Thay câu hỏi gợi ý bằng “Mỗi đội được đăng ký tối đa bao nhiêu thành viên?” → Gửi câu hỏi. Cắt quãng chờ, giữ trạng thái đang trả lời ngắn.
- **Điểm nhấn** — Ô nhập → nút gửi. Quay câu hỏi thật trên tài khoản quay.

**16 · 01:00–01:04 · Kiểm chứng câu trả lời**

> Mở nguồn bên dưới và kiểm tra thông tin trên trang của ban tổ chức.

- **Thao tác** — Dừng ở đoạn trả lời → Nguồn tham khảo → trang gốc, đúng mục liên quan.
- **Điểm nhấn** — Đánh dấu liên kết và điều khoản đã kiểm chứng. Không tự điền con số.

**17 · 01:04–01:08 · Quản lý hội thoại**

> Bạn có thể mở lại câu hỏi cũ hoặc bắt đầu phiên mới.

- **Thao tác** — Trở lại Trợ lý → Lịch sử hỏi đáp → xem một phiên → Phiên hỏi đáp mới.
- **Điểm nhấn** — Tô sáng thao tác mở, biểu tượng xóa rồi nút phiên mới. Không xóa.

### 01:08 • Thống kê

**18 · 01:08–01:12 · Chọn mùa thi**

> Trong Thống kê, chuyển từ tháng sang học kỳ để xem mùa thi cao điểm.

- **Thao tác** — /dashboard → mùa cao điểm → Theo học kỳ. Giữ bộ số liệu mặc định.
- **Điểm nhấn** — Hai nút thời gian → cột thay đổi. Không đọc thông tin thay đổi theo ngày.

**19 · 01:12–01:16 · Đọc số liệu**

> Đổi biểu đồ thành bảng để so sánh số cuộc thi theo lĩnh vực.

- **Thao tác** — Biểu đồ lĩnh vực → Xem dạng bảng → Biểu đồ.
- **Điểm nhấn** — Nút chuyển → một dòng dữ liệu → nút trở lại.

**20 · 01:16–01:20 · Tìm từ biểu đồ**

> Xem quy mô đội và các đơn vị tổ chức trước khi chọn cuộc thi.

- **Thao tác** — Lướt khối đơn vị tổ chức và tài trợ → biểu đồ hình thức → chọn một hình thức → danh sách đã lọc.
- **Điểm nhấn** — Phần biểu đồ được chọn → thẻ bộ lọc. Không ám chỉ chọn được nhà tài trợ.

### 01:20 • Ghép đội

**21 · 01:20–01:24 · Tìm đội đang tuyển**

> Với cuộc thi cho phép thi nhóm, mở Tìm và Lập đội thi.

- **Thao tác** — Mở chi tiết từ danh sách → Tìm & Lập đội thi → Đang tuyển.
- **Điểm nhấn** — Từ nút điều hướng đến thẻ có chỗ trống.

**22 · 01:24–01:28 · Xin tham gia**

> Chọn đội cần kỹ năng của bạn, rồi bấm Xin tham gia đội.

- **Thao tác** — Tài khoản ứng viên → đọc vai trò, kỹ năng, số chỗ → Xin tham gia đội.
- **Điểm nhấn** — Vai trò cần tuyển → nút xin tham gia.

**23 · 01:28–01:32 · Gửi Mini-CV**

> Điền vị trí, viết lời giới thiệu. Hệ thống gửi kèm Mini-CV của bạn.

- **Thao tác** — Nhập vị trí và “Mình phụ trách phân tích dữ liệu, rảnh tối thứ ba.” → Gửi yêu cầu.
- **Điểm nhấn** — Dòng đính kèm tự động → Gửi yêu cầu → Rút yêu cầu khi chờ duyệt. Giữ Rút yêu cầu trên màn hình, không bấm.

### 01:32 • Lập và quản lý đội

**24 · 01:32–01:36 · Tự lập đội**

> Muốn tự lập đội? Chọn Tạo đội mới, đặt tên và giới hạn thành viên.

- **Thao tác** — Cắt rõ sang góc nhìn trưởng đội trước khi có đội → Tạo đội mới → nhập tên → chọn giới hạn được phép.
- **Điểm nhấn** — Nhãn “Trưởng đội” → tên và số lượng. Quay cảnh này trước cảnh ứng tuyển.

**25 · 01:36–01:40 · Đăng nhu cầu tuyển**

> Chọn vai trò, kỹ năng cần tuyển, thêm mục tiêu rồi xác nhận tạo đội.

- **Thao tác** — Chọn vai trò → thêm SQL → mục tiêu → liên hệ nội bộ → Xác nhận tạo đội.
- **Điểm nhấn** — Thẻ kỹ năng → nút xác nhận. Không hiện thông tin liên hệ thật.

**26 · 01:40–01:44 · Duyệt thành viên**

> Trưởng đội xem hồ sơ ứng viên rồi duyệt hoặc từ chối yêu cầu.

- **Thao tác** — Liên quan đến tôi → đội do mình quản lý → thẻ ứng viên → xem CV mẫu → Duyệt.
- **Điểm nhấn** — Viền cụm Duyệt / Từ chối → số thành viên tăng sau khi duyệt.

**27 · 01:44–01:48 · Quản lý tuyển dụng**

> Bạn có thể sửa thông tin, đóng tuyển rồi mở lại khi cần.

- **Thao tác** — Chỉ tới Sửa → Đóng tuyển → trạng thái thay đổi → Mở tuyển.
- **Điểm nhấn** — Giữ nhãn “Trưởng đội”. Không bấm Mời rời hoặc Giải tán.

**28 · 01:48–01:52 · Quyền quản lý đội**

> Trưởng đội cũng có thể mời thành viên rời đội hoặc giải tán đội.

- **Thao tác** — Chỉ hiện hai nút trên đội quay riêng. Không kích hoạt hành động.
- **Điểm nhấn** — Chú thích “Góc nhìn trưởng đội”. Tắt hiệu ứng nhấp.

### 01:52 • Đội của tôi

**29 · 01:52–01:56 · Vai trò thành viên**

> Vào Đội thi để xem vai trò và danh sách đội bạn đã tham gia.

- **Thao tác** — Chỉ Rời đội ở chi tiết cuộc thi, không bấm → /teams → Xem trang đội & In.
- **Điểm nhấn** — Nhãn “Thành viên” → trạng thái chính thức → nút xem trang đội.

**30 · 01:56–02:00 · Chia sẻ và in**

> Sao chép liên kết, tóm tắt đội hoặc lưu danh sách thành viên thành PDF.

- **Thao tác** — /teams/[teamId] → Sao chép liên kết → Sao chép tóm tắt → In / Lưu PDF.
- **Điểm nhấn** — Nhấn sáng ba nút. Dừng ở bản xem trước, không in thật.

**31 · 02:00–02:04 · Tùy chọn cá nhân**

> Bạn có thể đổi giao diện sáng tối, hoặc đăng xuất từ menu tài khoản.

- **Thao tác** — Đổi giao diện tối và trở về sáng → mở menu tài khoản.
- **Điểm nhấn** — Biểu tượng giao diện → Đăng xuất. Không kết thúc phiên đang dùng.

### 02:04 • Kết

**32 · 02:04–02:08 · Bắt đầu khám phá**

> Giờ hãy mở Khám phá và tìm cuộc thi tiếp theo cho đội mình.

- **Thao tác** — Cắt về trang chủ. Con trỏ dừng tại Khám phá, nhạc hạ trong giây cuối.
- **Điểm nhấn** — Viền sáng Khám phá. Khi xem xong, cung cấp liên kết /competitions bên ngoài video.

## 3. Âm thanh và phụ đề

- Giọng nữ tiếng Việt hư cấu, thân thiện như sinh viên hướng dẫn bạn cùng lớp, nói rõ dấu, ngắt nhẹ sau động từ. Đọc ACDP là “a xê đê pê”, Mini-CV là “mi ni xi vi”, Ctrl K là “control ca”, PDF là “pê đê ép”. Tạo từng chương, đối chiếu cách phát âm trước khi ghép. Gắn nhãn giọng AI ở đầu và bên cạnh trình phát.
- Nhạc không lời 90 BPM, nhịp 4/4, piano điện nhẹ, bass mềm, nhịp gõ nhỏ, không lời hát. 128 giây tương ứng 48 ô nhịp. Cứ 8 giây là 3 ô nhịp. Mở nhẹ trong 0,4 giây, thêm nhịp khi bắt đầu tìm kiếm, giản lược ở cảnh đọc nguồn, trở lại khi vào đội và giảm dần 1,5 giây cuối.
- Khi có lời, đặt nền thấp hơn giọng khoảng 16–20 dB, nghe thử bằng loa điện thoại. Mục tiêu bản phối −16 LUFS tích hợp, đỉnh thực tối đa −1 dBTP. Chỉ thêm tiếng bấm nhẹ khi chuyển bước lớn. Không phát nhạc tự động trên trang chủ.
- WebVTT tiếng Việt bật sẵn, tối đa hai dòng, nền tối, chữ trắng. Tệp đi kèm chia theo 4 giây, cần căn lại vào âm thanh cuối. Nếu câu dài, rút lời trước khi tăng tốc giọng. Giữ bản chép lời và danh sách chương có thể bấm trong hộp thoại.

## 4. Trình tự quay và điều kiện thực hiện

1. Chuẩn bị hai tài khoản quay riêng trên môi trường kiểm thử. A là ứng viên, B là trưởng đội. Chọn một cuộc thi cho phép thi nhóm, có thông tin hạn, vòng thi, nguồn xác thực và câu trả lời AI trích đúng nguồn. Đặt tên đội nhất quán trong mọi lần quay. Dùng hồ sơ và PDF hư cấu, không dùng email, CV hay lịch sử thật.
2. Quay B tạo đội ở cảnh 24–25 trước. Quay A ở cảnh 1–23, gửi yêu cầu vào đúng đội đó. Quay B duyệt ở cảnh 26–28. Quay A sau khi được duyệt ở cảnh 29–32. Dựng lại theo thứ tự bảng. Dùng nhãn vai khi chuyển tài khoản, tránh tạo cảm giác một người tự duyệt cho mình.
3. Nếu chưa có đội phù hợp, chờ tạo trên môi trường thử. Nếu câu trả lời thiếu nguồn hoặc nguồn không khớp, chọn câu hỏi đã kiểm chứng và quay lại. Không tạo câu trả lời giả, không ghép hai cuộc thi thành một.
4. Xuất H.264, AAC stereo 48 kHz, faststart, poster và WebVTT. Giữ bản cũ cho tới khi duyệt. Khi thay trình phát, đổi URL sang phiên bản mới, cập nhật thời lượng, phụ đề và bản chữ, giữ tải theo yêu cầu, hỗ trợ Esc và trả tiêu điểm. Chỉ công bố sau khi kiểm tra.

## 5. Phạm vi đã kiểm tra

| Phạm vi | Bằng chứng và giới hạn |
|---|---|
| Phiên tài khoản thường | Đã mở tìm nhanh, danh sách, chi tiết, ghi chú, danh sách đã lưu, Mini-CV và biểu mẫu tạo đội. Đã đổi sáng/tối rồi khôi phục. Không gửi biểu mẫu hay thay đổi dữ liệu. |
| Trợ lý | Mở từ chi tiết GEFE đã chọn sẵn cuộc thi. Mở một hội thoại cũ có nguồn. Đây là hai lần kiểm tra riêng. Chưa gửi câu hỏi mới. |
| Thống kê | Đã chuyển sang học kỳ và chuyển biểu đồ lĩnh vực sang bảng. Liên kết từ biểu đồ đối chiếu trong mã. |
| Đội | Đã mở trang đội với vai trò thành viên, thấy các nút sao chép và in. “Chi tiết cuộc thi” từ đội hiện có trả 404 trong lần kiểm tra. Phải thử lại bằng đội quay trước khi ghi hình. “Xem trang đội & In” mở được. |
| Quyền và thao tác có tác động | Đăng ký, lưu, tải tệp, gửi yêu cầu, rút, duyệt, mời rời, giải tán và in thật chưa được thực hiện. Kiểm tra nhãn và nhánh quyền qua [biểu mẫu đội](../../apps/web/components/competitions/CompetitionTeamsSection.tsx), [trang đội](../../apps/web/components/teams/TeamSummarySheet.tsx), [đăng nhập](../../apps/web/app/login/page.tsx), [hồ sơ](../../apps/web/app/profile/page.tsx), [trợ lý](../../apps/web/components/copilot/CopilotWorkspace.tsx) và [biểu đồ](../../apps/web/components/charts/ChartCard.tsx). |

## 6. Nghiệm thu

Mở bảng phân cảnh và bấm chạy từ đầu. Kiểm tra câu đọc, mục tiêu và thứ tự chuyển vai. Khi có bản phim, xem trọn vẹn có tiếng và tắt tiếng, kiểm tra trên 375, 768, 1280 px và toàn màn hình. Kiểm tra không lộ dữ liệu riêng, nguồn khớp, không che nút, không thay đổi tỷ lệ trang, không tải MP4 trước khi bấm, dừng tiếng khi đóng. Đo riêng tốc độ cùng một thao tác trước và sau dựng. Đây là tiêu chí dự kiến, chưa phải kết quả đo bản phim mới.

## 7. Search Provenance & References

Đối chiếu cấu trúc chương và mô tả do nhà sản xuất công bố. Không suy ra tốc độ, hiệu ứng hoặc cách phối âm từ mô tả. Các thông số nghe nhìn trên là đề xuất riêng cho ACDP.

- [Asana, Getting started](https://help.asana.com/s/article/getting-started-video) — các mốc 00:10, 00:30, 01:08 và 01:33 cho thấy thứ tự từ tạo dự án, thêm việc đến cộng tác và công cụ nâng cao. ACDP chuyển từ hồ sơ và cuộc thi sang hành động chung của đội.
- [Slack, Video tutorials](https://slack.com/help/articles/360059976673-Slack-Video-Tutorials) và [Quick start](https://slack.com/help/articles/360059928654-How-to-use-Slack--your-quick-start-guide/) — tách tour tổng quan khỏi từng nhóm tác vụ. ACDP dùng các mốc chương để người đã biết tìm kiếm có thể vào thẳng phần đội.
- [Trello, Get started](https://support.atlassian.com/trello/docs/getting-started-with-trello-video-demo/) — hướng dẫn theo một thẻ xuyên qua các danh sách. ACDP theo một cuộc thi từ lúc tìm đến khi in hồ sơ đội. Đây là tham chiếu cách tổ chức nội dung.
- [ACDP](https://acdp-platform.vercel.app/) · [Khám phá](https://acdp-platform.vercel.app/competitions) · [Mini-CV](https://acdp-platform.vercel.app/profile) · [Đã lưu](https://acdp-platform.vercel.app/bookmarks) · [Trợ lý](https://acdp-platform.vercel.app/copilot) · [Thống kê](https://acdp-platform.vercel.app/dashboard) · [Đội thi](https://acdp-platform.vercel.app/teams).

Truy vấn đã chạy

- `site:slack.com help video getting started Slack quick tour channels messages`
- `site:notion.com help video getting started Notion basics video guides`
- `site:loom.com screen recording highlight mouse clicks cursor effects tutorial`
- `site:slack.com "Video" "tour" Slack quick start video transcript`
- `site:asana.com "video" "Asana" product tour 2 minutes projects tasks demo`
- `site:atlassian.com Trello getting started video boards cards lists tutorial video`
- `site:help.loom.com highlight mouse clicks recording emphasis cursor`
- `site:support.microsoft.com "Video" "Transcript" Microsoft Teams get started chat team training`
- `site:support.apple.com OR site:workspace.google.com OR site:help.dropbox.com "video transcript" getting started share files`
- `site:slack.com "Transcript" video "channels" getting started video demo slack`
- `site:help.miro.com "video" "00:" getting started Miro board tutorial timeline`
