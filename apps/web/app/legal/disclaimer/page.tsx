import type { Metadata } from "next";
import { BulletList, LegalPage, LegalSection } from "@/components/legal/LegalPage";

export const metadata: Metadata = { title: "Từ chối trách nhiệm" };

export default function DisclaimerPage() {
  return (
    <LegalPage
      title="Tuyên bố từ chối trách nhiệm"
      intro="ACDP là trang tổng hợp thông tin cuộc thi phục vụ học tập và nghiên cứu. Nội dung chỉ mang tính tham khảo và không thay thế thông báo chính thức của Ban tổ chức (BTC)."
    >
      <LegalSection heading="1. Bản chất của trang">
        <BulletList
          items={[
            "ACDP không phải Ban tổ chức, không đại diện cho BTC và không nhận đăng ký, lệ phí hay hồ sơ dự thi.",
            "Dữ liệu được thu thập tự động từ các trang công khai, sau đó được mô hình AI trích xuất và chuẩn hóa. Quy trình này có thể sai sót.",
            "Thông tin về thời hạn, giải thưởng, điều kiện tham gia, lệ phí và thể lệ có thể thay đổi bất cứ lúc nào mà ACDP chưa kịp cập nhật.",
          ]}
        />
      </LegalSection>
      <LegalSection heading="2. Bạn cần tự kiểm tra nguồn">
        <BulletList
          items={[
            "Trước khi đăng ký, nộp hồ sơ hoặc chuyển tiền, hãy mở trang chính thức của BTC và đối chiếu mọi thông tin quan trọng.",
            "Xác minh tên miền bằng cách tự gõ địa chỉ hoặc tra từ kênh chính thống của đơn vị tổ chức (trường, doanh nghiệp, cơ quan nhà nước).",
            "Không cung cấp mật khẩu, mã OTP, số thẻ hoặc giấy tờ tùy thân cho bất kỳ trang nào chỉ vì trang đó xuất hiện trên ACDP.",
            "Cuộc thi thu phí bất thường, yêu cầu chuyển khoản cá nhân hoặc hứa hẹn giải thưởng phi thực tế cần được xem là dấu hiệu rủi ro.",
          ]}
        />
      </LegalSection>
      <LegalSection heading="3. Rủi ro từ liên kết bên ngoài">
        <p>
          Mỗi cuộc thi dẫn tới website của bên thứ ba mà ACDP không kiểm soát. Các trang này có thể đã đổi nội dung, đổi chủ sở hữu tên miền,
          hết hạn, bị chuyển hướng (redirect) sai, bị chiếm quyền hoặc bị chèn mã độc sau thời điểm ACDP thu thập dữ liệu. Xem thêm{" "}
          <a className="underline" href="/legal/security-warnings">
            Cảnh báo an toàn
          </a>
          .
        </p>
      </LegalSection>
      <LegalSection heading="4. Trợ lý AI (RAG)">
        <BulletList
          items={[
            "Câu trả lời do mô hình ngôn ngữ sinh ra từ dữ liệu đã thu thập, có thể thiếu, lỗi thời hoặc hiểu sai. Hãy đối chiếu với trích dẫn nguồn đi kèm.",
            "Câu trả lời không phải tư vấn pháp lý, học thuật hay tài chính.",
          ]}
        />
      </LegalSection>
      <LegalSection heading="5. Giới hạn trách nhiệm">
        <p>
          Trong phạm vi pháp luật cho phép, nhóm phát triển ACDP không chịu trách nhiệm về thiệt hại trực tiếp hoặc gián tiếp phát sinh từ việc
          sử dụng thông tin trên trang, bao gồm bỏ lỡ hạn đăng ký, mất phí, mất dữ liệu hoặc thiết bị bị nhiễm mã độc do truy cập trang bên thứ ba.
          Dịch vụ được cung cấp &quot;nguyên trạng&quot;, không có bảo đảm về tính liên tục hay chính xác tuyệt đối.
        </p>
      </LegalSection>
      <LegalSection heading="6. Báo lỗi và yêu cầu gỡ nội dung">
        <p>
          Nếu bạn là BTC hoặc phát hiện thông tin sai, liên kết độc hại, nội dung xâm phạm quyền, hãy báo cho nhóm phát triển qua kênh liên hệ của
          dự án. Nội dung được xác minh là sai hoặc nguy hại sẽ được chỉnh sửa hoặc gỡ bỏ trong thời gian sớm nhất có thể.
        </p>
      </LegalSection>
      <LegalSection heading="7. Bản quyền và nhãn hiệu">
        <p>
          Tên cuộc thi, logo và nội dung gốc thuộc quyền sở hữu của BTC hoặc chủ sở hữu tương ứng. ACDP chỉ trích dẫn ngắn, kèm liên kết nguồn,
          với mục đích tham khảo phi thương mại.
        </p>
      </LegalSection>
    </LegalPage>
  );
}
