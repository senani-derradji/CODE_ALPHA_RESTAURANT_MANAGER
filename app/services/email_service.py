import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.image import MIMEImage
from typing import Optional

from app.config import settings
from app.utils.logger import get_logger

logger = get_logger(__name__)


class EmailService:
    SMTP_SERVER = "smtp.gmail.com"
    SMTP_PORT = 587

    @classmethod
    async def send_email(
        cls,
        recipient: str,
        subject: str,
        body: str,
        html_body: Optional[str] = None,
        inline_images: Optional[dict[str, bytes]] = None,
        # inline_images = {"cid_name": <raw PNG bytes>, ...}
        # Reference in HTML as:  <img src="cid:cid_name" />
    ) -> bool:
        logger.debug("Sending email to %s | subject: %s", recipient, subject)

        if inline_images:
            outer = MIMEMultipart("mixed")
            outer["From"]    = settings.SENDER_EMAIL
            outer["To"]      = recipient
            outer["Subject"] = subject
            alternative = MIMEMultipart("alternative")
            alternative.attach(MIMEText(body, "plain"))
            if html_body:
                related = MIMEMultipart("related")
                related.attach(MIMEText(html_body, "html"))
                for cid, img_bytes in inline_images.items():
                    img_part = MIMEImage(img_bytes, _subtype="png")
                    img_part.add_header("Content-ID", f"<{cid}>")
                    img_part.add_header(
                        "Content-Disposition", "inline", filename=f"{cid}.png"
                    )
                    related.attach(img_part)
                alternative.attach(related)
            outer.attach(alternative)
            message = outer
        else:
            message = MIMEMultipart("alternative")
            message["From"]    = settings.SENDER_EMAIL
            message["To"]      = recipient
            message["Subject"] = subject
            message.attach(MIMEText(body, "plain"))
            if html_body:
                message.attach(MIMEText(html_body, "html"))

        server = None
        try:
            server = smtplib.SMTP(cls.SMTP_SERVER, cls.SMTP_PORT, timeout=30)
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(settings.SENDER_EMAIL, settings.EMAIL_APP_PASSWORD)
            server.sendmail(settings.SENDER_EMAIL, recipient, message.as_string())
            logger.info("Email sent to %s | subject: %s", recipient, subject)
            return True
        except smtplib.SMTPAuthenticationError as exc:
            logger.error("SMTP auth failed for sender %s: %s", settings.SENDER_EMAIL, exc)
            raise RuntimeError(f"SMTP authentication failed — check SENDER_EMAIL and EMAIL_APP_PASSWORD: {exc}")
        except smtplib.SMTPException as exc:
            logger.error("SMTP error sending to %s: %s", recipient, exc)
            raise RuntimeError(f"Failed to send email (SMTP error): {exc}")
        except OSError as exc:
            logger.error("Network error connecting to SMTP server: %s", exc)
            raise RuntimeError(f"Failed to connect to SMTP server: {exc}")
        finally:
            if server:
                try:
                    server.quit()
                except Exception:
                    pass

    # ── send with attachment ──────────────────────────────────────────────────

    @classmethod
    async def send_email_with_attachment(
        cls,
        recipient: str,
        subject: str,
        body: str,
        html_body: Optional[str] = None,
        attachment_bytes: Optional[bytes] = None,
        attachment_filename: str = "attachment",
        attachment_mime: str = "application/octet-stream",
    ) -> bool:
        from email.mime.base import MIMEBase
        from email import encoders

        logger.debug("Sending email with attachment '%s' to %s", attachment_filename, recipient)

        outer = MIMEMultipart("mixed")
        outer["From"]    = settings.SENDER_EMAIL
        outer["To"]      = recipient
        outer["Subject"] = subject

        alt = MIMEMultipart("alternative")
        alt.attach(MIMEText(body, "plain"))
        if html_body:
            alt.attach(MIMEText(html_body, "html"))
        outer.attach(alt)

        if attachment_bytes:
            main_type, sub_type = attachment_mime.split("/", 1)
            part = MIMEBase(main_type, sub_type)
            part.set_payload(attachment_bytes)
            encoders.encode_base64(part)
            part.add_header(
                "Content-Disposition", "attachment", filename=attachment_filename
            )
            outer.attach(part)

        server = None
        try:
            server = smtplib.SMTP(cls.SMTP_SERVER, cls.SMTP_PORT, timeout=30)
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(settings.SENDER_EMAIL, settings.EMAIL_APP_PASSWORD)
            server.sendmail(settings.SENDER_EMAIL, recipient, outer.as_string())
            logger.info("Email with attachment sent to %s | subject: %s", recipient, subject)
            return True
        except smtplib.SMTPAuthenticationError as exc:
            logger.error("SMTP auth failed for sender %s: %s", settings.SENDER_EMAIL, exc)
            raise RuntimeError(f"SMTP authentication failed: {exc}")
        except smtplib.SMTPException as exc:
            logger.error("SMTP error sending attachment to %s: %s", recipient, exc)
            raise RuntimeError(f"Failed to send email with attachment (SMTP error): {exc}")
        except OSError as exc:
            logger.error("Network error sending attachment to %s: %s", recipient, exc)
            raise RuntimeError(f"Failed to connect to SMTP server: {exc}")
        finally:
            if server:
                try:
                    server.quit()
                except Exception:
                    pass
