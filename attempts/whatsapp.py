import requests

from django.conf import settings


def format_whatsapp_number(phone_number):
    """
    Convert a Nigerian WhatsApp number to international format.

    Examples:

    08012345678
        -> 2348012345678

    +2348012345678
        -> 2348012345678

    2348012345678
        -> 2348012345678
    """

    if not phone_number:
        return ""

    phone_number = str(phone_number).strip()

    # Remove common formatting characters
    phone_number = (
        phone_number
        .replace(" ", "")
        .replace("-", "")
        .replace("(", "")
        .replace(")", "")
    )

    # +2348012345678 -> 2348012345678
    if phone_number.startswith("+"):
        phone_number = phone_number[1:]

    # 08012345678 -> 2348012345678
    elif phone_number.startswith("0"):
        phone_number = "234" + phone_number[1:]

    return phone_number


def send_exam_result_whatsapp(attempt):
    """
    Automatically send the student's examination result
    to the WhatsApp number stored in:

        Student.whatsapp_number

    Returns:

        (True, message)
        (False, error_message)
    """

    student = attempt.student
    quiz = attempt.quiz
    course = quiz.course

    # =========================================================
    # STUDENT WHATSAPP NUMBER
    # =========================================================

    phone_number = format_whatsapp_number(
        student.whatsapp_number
    )

    if not phone_number:
        return (
            False,
            "Student does not have a WhatsApp number."
        )

    # =========================================================
    # WHATSAPP SETTINGS
    # =========================================================

    api_version = getattr(
        settings,
        "WHATSAPP_API_VERSION",
        ""
    )

    phone_number_id = getattr(
        settings,
        "WHATSAPP_PHONE_NUMBER_ID",
        ""
    )

    access_token = getattr(
        settings,
        "WHATSAPP_ACCESS_TOKEN",
        ""
    )

    site_url = getattr(
        settings,
        "SITE_URL",
        ""
    ).rstrip("/")

    # =========================================================
    # CHECK SETTINGS
    # =========================================================

    if not api_version:
        return (
            False,
            "WHATSAPP_API_VERSION is not configured."
        )

    if not phone_number_id:
        return (
            False,
            "WHATSAPP_PHONE_NUMBER_ID is not configured."
        )

    if not access_token:
        return (
            False,
            "WHATSAPP_ACCESS_TOKEN is not configured."
        )

    if not site_url:
        return (
            False,
            "SITE_URL is not configured."
        )

    # =========================================================
    # RESULT INFORMATION
    # =========================================================

    score = attempt.score or 0
    pass_mark = quiz.pass_mark or 0

    if score >= pass_mark:
        status = "PASSED"
    else:
        status = "BELOW PASS MARK"

    # =========================================================
    # RESULT PAGE
    # =========================================================

    result_url = (
        f"{site_url}/result/{attempt.token}/"
    )

    # =========================================================
    # WHATSAPP MESSAGE
    # =========================================================

    message = (
        f"Hello {student.full_name},\n\n"
        f"Your examination result has been released.\n\n"
        f"D-CDR CBT PORTAL\n"
        f"====================\n\n"
        f"Student: {student.full_name}\n"
        f"Course: {course.title}\n"
        f"Course Code: {course.code}\n"
        f"Examination: {quiz.title}\n"
        f"Quiz Code: {quiz.code}\n"
        f"Score: {score}\n"
        f"Pass Mark: {pass_mark}\n"
        f"Status: {status}\n\n"
        f"View your complete examination result:\n"
        f"{result_url}\n\n"
        f"Thank you for using D-CDR CBT Portal."
    )

    # =========================================================
    # WHATSAPP CLOUD API URL
    # =========================================================

    api_url = (
        f"https://graph.facebook.com/"
        f"{api_version}/"
        f"{phone_number_id}/messages"
    )

    # =========================================================
    # HEADERS
    # =========================================================

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
    }

    # =========================================================
    # REQUEST DATA
    # =========================================================

    payload = {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": phone_number,
        "type": "text",
        "text": {
            "preview_url": True,
            "body": message,
        },
    }

    # =========================================================
    # SEND
    # =========================================================

    try:

        response = requests.post(
            api_url,
            headers=headers,
            json=payload,
            timeout=20,
        )

        # Try to read JSON response
        try:
            response_data = response.json()
        except ValueError:
            response_data = {}

        # =====================================================
        # SUCCESS
        # =====================================================

        if response.ok:

            return (
                True,
                "Result sent successfully to WhatsApp."
            )

        # =====================================================
        # WHATSAPP ERROR
        # =====================================================

        error_data = response_data.get(
            "error",
            {}
        )

        error_message = error_data.get(
            "message",
            "WhatsApp could not send the result."
        )

        return (
            False,
            error_message
        )

    except requests.RequestException as error:

        return (
            False,
            f"WhatsApp connection error: {error}"
        )