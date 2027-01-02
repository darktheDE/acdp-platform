import type { Metadata } from "next";
import { BulletList, LegalPage, LegalSection } from "@/components/legal/LegalPage";

export const metadata: Metadata = { title: "Điều khoản sử dụng" };

export default function TermsPage() {
  return (
    <LegalPage
      title="Điều khoản sử dụng"
      intro="Bằng việc truy cập hoặc tạo tài khoản trên ACDP, bạn xác nhận đã đọc và đồng ý với các điều khoản dưới đây. ACDP là sản phẩm học thuật, phi thương mại."
    >
      <LegalSection heading="1. Phạm vi dịch vụ">
        <p>
          ACDP tổng hợp, chuẩn hóa và trực quan hóa thông tin cuộc thi công nghệ dành cho sinh viên, kèm trợ lý hỏi đáp dựa trên dữ liệu đã thu thập.
          Dịch vụ có thể thay đổi, tạm ngừng hoặc chấm dứt mà không cần báo trước.
        </p>
      </LegalSection>
      <LegalSection heading="2. Tài khoản">
        <BulletList
          items={[
            "Bạn cung cấp thông tin trung thực và tự bảo mật mật khẩu; mọi hoạt động từ tài khoản được xem là của bạn.",
            "Bạn có thể yêu cầu xóa tài khoản theo mục Quyền của bạn trong Chính sách quyền riêng tư.",
          ]}
        />
      </LegalSection>
      <LegalSection heading="3. Hành vi bị cấm">
        <BulletList
          items={[
            "Thu thập dữ liệu hàng loạt bằng công cụ tự động, tấn công, dò quét lỗ hổng hoặc làm quá tải hệ thống.",
            "Gửi nội dung giả mạo, độc hại, quảng cáo rác hoặc xâm phạm quyền của người khác trong tính năng tìm đội và hồ sơ.",
            "Cố ý khai thác Trợ lý AI để tạo nội dung trái pháp luật hoặc vượt qua giới hạn sử dụng.",
          ]}
        />
      </LegalSection>
      <LegalSection heading="4. Nội dung do người dùng tạo">
        <p>
          Thông tin bạn đăng (hồ sơ, tin tìm đội) do bạn chịu trách nhiệm. Quản trị viên có quyền gỡ nội dung vi phạm hoặc khóa tài khoản vi phạm điều khoản.
        </p>
      </LegalSection>
      <LegalSection heading="5. Liên kết và giới hạn trách nhiệm">
        <p>
          ACDP không kiểm soát website bên thứ ba và không chịu trách nhiệm về nội dung hay tính an toàn của các trang đó. Vui lòng đọc{" "}
          <a className="underline" href="/legal/disclaimer">
            Tuyên bố từ chối trách nhiệm
          </a>{" "}
          và{" "}
          <a className="underline" href="/legal/security-warnings">
            Cảnh báo an toàn
          </a>
          .
        </p>
      </LegalSection>
      <LegalSection heading="6. Thay đổi điều khoản và luật áp dụng">
        <p>
          Điều khoản có thể được cập nhật; việc tiếp tục sử dụng sau khi cập nhật được hiểu là chấp nhận. Điều khoản chịu sự điều chỉnh của pháp luật
          Việt Nam.
        </p>
      </LegalSection>
    </LegalPage>
  );
}
