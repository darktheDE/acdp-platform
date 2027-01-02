import type { Metadata } from "next";
import { BulletList, LegalPage, LegalSection } from "@/components/legal/LegalPage";

export const metadata: Metadata = { title: "Cảnh báo an toàn khi mở liên kết ngoài" };

export default function SecurityWarningsPage() {
  return (
    <LegalPage
      title="Cảnh báo an toàn khi mở liên kết ngoài"
      intro="Liên kết trên ACDP dẫn tới website của bên thứ ba. Một trang từng an toàn vẫn có thể bị đổi nội dung, chuyển hướng hoặc bị tấn công về sau. Hãy đọc kỹ các rủi ro dưới đây."
    >
      <LegalSection heading="1. Giao diện xác minh giả mạo (fake CAPTCHA / giả Cloudflare)">
        <p>
          Kẻ tấn công có thể chèn vào trang bị xâm nhập một khung giống &quot;Xác minh bạn là con người&quot; hoặc Cloudflare Turnstile. Sau khi bạn
          bấm, trang yêu cầu nhấn <strong>Win + R</strong>, dán (<strong>Ctrl + V</strong>) rồi nhấn <strong>Enter</strong>, hoặc mở Terminal/PowerShell để
          &quot;hoàn tất xác minh&quot;. Thực chất trang đã tự sao chép một lệnh độc hại vào clipboard; khi bạn dán và chạy, máy sẽ bị cài mã đánh cắp
          mật khẩu, cookie đăng nhập và ví tiền điện tử (kỹ thuật thường gọi là ClickFix).
        </p>
        <BulletList
          items={[
            <strong key="a">Cloudflare và các dịch vụ CAPTCHA chính thống không bao giờ yêu cầu bạn mở Run, Terminal hay PowerShell, cũng không yêu cầu dán lệnh.</strong>,
            "Nếu gặp yêu cầu như vậy, hãy đóng tab ngay và không chạy bất cứ thứ gì.",
            "Nếu đã lỡ chạy lệnh: ngắt mạng, dùng thiết bị khác để đổi mật khẩu các tài khoản quan trọng và đăng xuất mọi phiên, rồi quét máy bằng phần mềm bảo mật hoặc cài lại hệ điều hành.",
          ]}
        />
      </LegalSection>
      <LegalSection heading="2. Chuyển hướng sai (redirect) và tên miền hết hạn">
        <BulletList
          items={[
            "Tên miền của cuộc thi cũ có thể hết hạn và bị người khác mua lại để đặt nội dung lừa đảo hoặc quảng cáo độc hại.",
            "Liên kết có thể bị chuyển hướng qua nhiều bước tới trang khác hẳn. Hãy nhìn thanh địa chỉ sau khi trang tải xong và so với tên miền bạn kỳ vọng.",
            "Cẩn thận với tên miền giả mạo tương tự (thay ký tự, thêm từ khóa, đuôi lạ) và liên kết rút gọn.",
          ]}
        />
      </LegalSection>
      <LegalSection heading="3. Dấu hiệu cần dừng lại">
        <BulletList
          items={[
            "Trang đòi tải file .exe, .msi, .zip, .apk hoặc cài tiện ích trình duyệt để xem nội dung.",
            "Yêu cầu nhập mật khẩu email/mạng xã hội, mã OTP, mã khôi phục hoặc chụp giấy tờ tùy thân để “xác minh dự thi”.",
            "Yêu cầu chuyển khoản vào tài khoản cá nhân, hoặc nạp tiền/mua thẻ để giữ suất thi.",
            "Cửa sổ bật lên báo nhiễm virus, trúng thưởng hoặc hết hạn phiên với nút bấm gấp.",
            "Biểu mẫu đăng ký nằm ở tên miền khác với trang thông báo chính thức của BTC mà không có giải thích.",
          ]}
        />
      </LegalSection>
      <LegalSection heading="4. Cách mở liên kết an toàn hơn">
        <BulletList
          items={[
            "Đối chiếu thông báo trên kênh chính thức của trường, doanh nghiệp hoặc cơ quan tổ chức trước khi đăng ký.",
            "Cập nhật trình duyệt và hệ điều hành, bật bảo vệ chống lừa đảo (Safe Browsing / SmartScreen), dùng tài khoản máy không có quyền quản trị khi duyệt web.",
            "Bật xác thực hai lớp cho email và tài khoản học tập; dùng trình quản lý mật khẩu (nó sẽ không tự điền ở tên miền giả).",
            "Không dùng cùng một mật khẩu cho ACDP và các dịch vụ khác.",
          ]}
        />
      </LegalSection>
      <LegalSection heading="5. Những điều ACDP cam kết và không cam kết">
        <BulletList
          items={[
            "ACDP không bao giờ yêu cầu bạn chạy lệnh, cài phần mềm hoặc cung cấp mã OTP. Nếu thấy yêu cầu như vậy xuất hiện trên tên miền của ACDP, hãy coi đó là bất thường và báo cho nhóm phát triển.",
            "ACDP không thể kiểm tra liên tục nội dung hiện tại của mọi website bên thứ ba và không bảo đảm các trang đó luôn an toàn.",
          ]}
        />
      </LegalSection>
      <LegalSection heading="6. Báo cáo trang nghi ngờ">
        <p>
          Nếu phát hiện liên kết sai, độc hại hoặc giả mạo trên ACDP, hãy gửi địa chỉ cuộc thi và ảnh chụp màn hình cho nhóm phát triển để gỡ khỏi
          danh sách. Bạn cũng có thể báo cáo trang lừa đảo tới Google Safe Browsing và Trung tâm Giám sát an toàn không gian mạng quốc gia (NCSC).
        </p>
      </LegalSection>
    </LegalPage>
  );
}
