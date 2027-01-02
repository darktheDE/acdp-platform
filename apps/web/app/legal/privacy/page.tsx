import type { Metadata } from "next";
import { BulletList, LegalPage, LegalSection } from "@/components/legal/LegalPage";

export const metadata: Metadata = { title: "Chính sách quyền riêng tư" };

export default function PrivacyPage() {
  return (
    <LegalPage
      title="Chính sách quyền riêng tư"
      intro="Văn bản này mô tả dữ liệu cá nhân ACDP xử lý, mục đích và quyền của bạn, dựa trên Nghị định 13/2023/NĐ-CP và Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15 (hiệu lực từ 01/01/2026)."
    >
      <LegalSection heading="1. Dữ liệu chúng tôi xử lý">
        <BulletList
          items={[
            "Dữ liệu tài khoản: email, họ tên, mật khẩu (lưu dưới dạng băm), vai trò.",
            "Dữ liệu hồ sơ bạn tự nhập (Mini-CV, mã sinh viên nếu có, thông tin tìm đội).",
            "Dữ liệu sử dụng: cuộc thi đã lưu, lịch sử hỏi đáp với Trợ lý AI, nhật ký truy cập kỹ thuật (địa chỉ IP, trình duyệt) phục vụ bảo mật và giới hạn tần suất.",
            "Dữ liệu cuộc thi công khai thu thập từ website của BTC không phải dữ liệu cá nhân của người dùng.",
          ]}
        />
      </LegalSection>
      <LegalSection heading="2. Mục đích và cơ sở xử lý">
        <BulletList
          items={[
            "Cung cấp chức năng: đăng nhập, lưu cuộc thi, tìm đội, hỏi đáp.",
            "Bảo mật hệ thống và ngăn chặn lạm dụng.",
            "Nghiên cứu, thống kê ẩn danh phục vụ đồ án học thuật.",
            "Việc xử lý dựa trên sự đồng ý của bạn khi đăng ký; bạn có thể rút lại bất cứ lúc nào.",
          ]}
        />
      </LegalSection>
      <LegalSection heading="3. Bên xử lý và chuyển dữ liệu">
        <p>
          Hệ thống sử dụng các nhà cung cấp hạ tầng và AI bên ngoài (lưu trữ đám mây, cơ sở dữ liệu, mô hình ngôn ngữ). Nội dung câu hỏi gửi tới Trợ lý AI có
          thể được chuyển tới nhà cung cấp mô hình để xử lý, có thể ở ngoài Việt Nam. Hãy không nhập thông tin nhạy cảm vào khung hỏi đáp. ACDP không bán dữ
          liệu cá nhân.
        </p>
      </LegalSection>
      <LegalSection heading="4. Cookie và lưu trữ cục bộ">
        <p>
          ACDP dùng cookie/bộ nhớ trình duyệt cần thiết để duy trì phiên đăng nhập và lưu tùy chọn giao diện (sáng/tối). Chúng tôi không dùng cookie quảng cáo
          hay theo dõi xuyên trang.
        </p>
      </LegalSection>
      <LegalSection heading="5. Thời gian lưu trữ và bảo mật">
        <BulletList
          items={[
            "Dữ liệu tài khoản được lưu đến khi bạn yêu cầu xóa hoặc tài khoản bị xóa do không hoạt động.",
            "Áp dụng băm mật khẩu, giới hạn tần suất truy cập, kiểm soát vai trò. Không có hệ thống nào an toàn tuyệt đối; nếu xảy ra sự cố ảnh hưởng dữ liệu cá nhân, chúng tôi sẽ thông báo theo quy định.",
          ]}
        />
      </LegalSection>
      <LegalSection heading="6. Quyền của bạn">
        <p>
          Bạn có quyền được biết, truy cập, chỉnh sửa, xóa dữ liệu, rút lại sự đồng ý, hạn chế hoặc phản đối xử lý, và khiếu nại. Để thực hiện, hãy gửi yêu cầu tới
          nhóm phát triển qua kênh liên hệ của dự án; chúng tôi sẽ phản hồi trong thời hạn luật định.
        </p>
      </LegalSection>
      <LegalSection heading="7. Người dưới 18 tuổi">
        <p>Người dưới 18 tuổi cần có sự đồng ý của cha mẹ hoặc người giám hộ trước khi tạo tài khoản.</p>
      </LegalSection>
      <LegalSection heading="8. Thay đổi chính sách">
        <p>Chính sách có thể được cập nhật; ngày cập nhật hiển thị ở đầu trang.</p>
      </LegalSection>
    </LegalPage>
  );
}
