
import random
from datetime import timedelta

from django.db import transaction
from django.shortcuts import render, get_object_or_404, redirect
from django.utils import timezone
from django.http import HttpResponseForbidden

from examinations.models import Quiz, Option
from .models import Student, Attempt, AttemptQuestion, StudentAnswer
from .forms import StudentDetailsForm
from io import BytesIO
from docx import Document
from django.http import HttpResponse
from django.contrib.auth.decorators import login_required

from .models import AttemptQuestion

from .whatsapp import send_exam_result_whatsapp

def start_attempt(request, code, slug):
    quiz = get_object_or_404(
        Quiz,
        code=code,
        slug=slug,
        is_published=True
    )

    if not quiz.is_open:
        return HttpResponseForbidden(
            "This examination is not currently available."
        )

    # Check whether the question bank contains enough questions.
    available_questions = quiz.questions.count()

    if available_questions < quiz.questions_to_show:
        return HttpResponseForbidden(
            f"This examination requires {quiz.questions_to_show} questions, "
            f"but only {available_questions} questions are available."
        )

    if request.method == "POST":
        form = StudentDetailsForm(request.POST)

        if form.is_valid():

            with transaction.atomic():

                student = form.save()

                now = timezone.now()

                attempt = Attempt.objects.create(
                    student=student,
                    quiz=quiz,
                    started_at=now,
                    deadline=now + timedelta(
                        minutes=quiz.duration_minutes
                    )
                )

                # Select random questions for this particular attempt.
                question_bank = list(quiz.questions.all())

                selected_questions = random.sample(
                    question_bank,
                    quiz.questions_to_show
                )

                # Save the selected questions permanently.
                AttemptQuestion.objects.bulk_create([
                    AttemptQuestion(
                        attempt=attempt,
                        question=question,
                        position=position
                    )
                    for position, question in enumerate(
                        selected_questions,
                        start=1
                    )
                ])

            return redirect("take_exam", token=attempt.token)

    else:
        form = StudentDetailsForm()

    return render(
        request,
        "students/student_details.html",
        {
            "quiz": quiz,
            "form": form
        }
    )


def take_exam(request, token):
    attempt = get_object_or_404(
        Attempt.objects.select_related("quiz", "student"),
        token=token
    )

    if attempt.is_submitted:
        return redirect("exam_result", token=token)

    if timezone.now() >= attempt.deadline:
        submit_attempt(attempt)
        return redirect("exam_result", token=token)

    # Retrieve only questions saved for this student's attempt.
    attempt_questions = (
        AttemptQuestion.objects
        .filter(attempt=attempt)
        .select_related("question")
        .prefetch_related("question__options")
        .order_by("position")
    )

    questions = [
        item.question for item in attempt_questions
    ]

    if request.method == "POST":

        with transaction.atomic():

            for question in questions:

                selected_id = request.POST.get(
                    f"question_{question.id}"
                )

                # Ensure the selected option belongs to this question.
                option = (
                    Option.objects.filter(
                        pk=selected_id,
                        question=question
                    ).first()
                    if selected_id else None
                )

                StudentAnswer.objects.update_or_create(
                    attempt=attempt,
                    question=question,
                    defaults={
                        "selected_option": option
                    }
                )

            if request.POST.get("submit_exam") == "1":
                submit_attempt(attempt)
                return redirect("exam_result", token=token)

    remaining = max(
        0,
        int(
            (attempt.deadline - timezone.now()).total_seconds()
        )
    )

    saved = {
        answer.question_id: answer.selected_option_id
        for answer in attempt.answers.all()
    }

    return render(
        request,
        "examinations/take_exam.html",
        {
            "attempt": attempt,
            "questions": questions,
            "remaining": remaining,
            "saved": saved,
        }
    )


def submit_attempt(attempt):
    """
    Submit an examination attempt, calculate the score,
    save the result, and automatically send the result
    to the student's WhatsApp number.
    """

    # Prevent submitting the same attempt more than once
    if attempt.is_submitted:
        return

    score = 0

    # ---------------------------------------------------------
    # GET ONLY QUESTIONS ASSIGNED TO THIS ATTEMPT
    # ---------------------------------------------------------

    assigned_question_ids = (
        AttemptQuestion.objects
        .filter(
            attempt=attempt
        )
        .values_list(
            "question_id",
            flat=True
        )
    )

    # ---------------------------------------------------------
    # GET STUDENT ANSWERS
    # ---------------------------------------------------------

    answers = (
        attempt.answers
        .filter(
            question_id__in=assigned_question_ids
        )
        .select_related(
            "selected_option",
            "question"
        )
    )

    # ---------------------------------------------------------
    # CALCULATE SCORE
    # ---------------------------------------------------------

    for answer in answers:

        if (
            answer.selected_option
            and answer.selected_option.is_correct
        ):
            score += answer.question.marks

    # ---------------------------------------------------------
    # SAVE RESULT
    # ---------------------------------------------------------

    attempt.score = score
    attempt.submitted_at = timezone.now()
    attempt.is_submitted = True

    attempt.save(
        update_fields=[
            "score",
            "submitted_at",
            "is_submitted",
        ]
    )

    # ---------------------------------------------------------
    # SEND RESULT AUTOMATICALLY TO WHATSAPP
    # ---------------------------------------------------------

    try:
        send_exam_result_whatsapp(attempt)

    except Exception as error:
        # WhatsApp failure must not affect the saved examination result.
        print(
            f"WhatsApp result notification failed: {error}"
        )


def exam_result(request, token):

    attempt = get_object_or_404(
        Attempt.objects.select_related(
            "quiz",
            "student",
            "quiz__course",
        ),
        token=token,
        is_submitted=True,
    )

    # ---------------------------------------------------------
    # GET QUESTIONS ASSIGNED TO THIS ATTEMPT
    # ---------------------------------------------------------

    attempt_questions = (
        AttemptQuestion.objects
        .filter(
            attempt=attempt
        )
        .select_related(
            "question"
        )
        .prefetch_related(
            "question__options"
        )
        .order_by(
            "position"
        )
    )

    questions = [
        item.question
        for item in attempt_questions
    ]

    # ---------------------------------------------------------
    # GET STUDENT ANSWERS
    # ---------------------------------------------------------

    student_answers = (
        StudentAnswer.objects
        .filter(
            attempt=attempt,
            question__in=questions,
        )
        .select_related(
            "selected_option"
        )
    )

    # ---------------------------------------------------------
    # CREATE ANSWER MAP
    # ---------------------------------------------------------

    answer_map = {
        answer.question_id:
        answer.selected_option_id
        for answer in student_answers
    }

    # ---------------------------------------------------------
    # BUILD QUESTION REVIEW
    # ---------------------------------------------------------

    question_reviews = []

    for question in questions:

        question_reviews.append({
            "question": question,

            "selected_option_id": (
                answer_map.get(
                    question.id
                )
            ),
        })

    # ---------------------------------------------------------
    # DISPLAY RESULT
    # ---------------------------------------------------------

    return render(
        request,
        "students/result.html",
        {
            "attempt": attempt,
            "questions": questions,
            "question_reviews": question_reviews,
        }
    )


from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, render

from .models import Quiz, Attempt


@login_required
def coordinator_quiz_results(request, quiz_id):

    quiz = get_object_or_404(
        Quiz,
        pk=quiz_id,
        course__created_by=request.user
    )

    # All submitted attempts
    attempts = (
        Attempt.objects
        .filter(
            quiz=quiz,
            is_submitted=True
        )
        .select_related(
            "student",
            "quiz"
        )
        .order_by("-submitted_at")
    )

    # Leadership board
    # Highest score comes first
    leaderboard = (
        Attempt.objects
        .filter(
            quiz=quiz,
            is_submitted=True
        )
        .select_related("student")
        .order_by("-score", "submitted_at")
    )

    return render(
        request,
        "coordinator/quiz_results.html",
        {
            "quiz": quiz,
            "attempts": attempts,
            "leaderboard": leaderboard,
        }
    )


@login_required
def coordinator_student_result(request, token):
    attempt = get_object_or_404(
        Attempt.objects.select_related("quiz", "student"),
        token=token,
        is_submitted=True,
        quiz__course__created_by=request.user
    )

    attempt_questions = (
        AttemptQuestion.objects
        .filter(attempt=attempt)
        .select_related("question")
        .prefetch_related("question__options")
        .order_by("position")
    )

    questions = [
        item.question for item in attempt_questions
    ]

    student_answers = (
        StudentAnswer.objects
        .filter(attempt=attempt, question__in=questions)
        .select_related("selected_option")
    )

    answer_map = {
        answer.question_id: answer.selected_option
        for answer in student_answers
    }

    question_reviews = []

    for question in questions:
        selected = answer_map.get(question.id)

        correct_option = question.options.filter(
            is_correct=True
        ).first()

        question_reviews.append({
            "question": question,
            "selected_option": selected,
            "correct_option": correct_option,
            "is_correct": (
                selected is not None
                and selected.is_correct
            ),
        })

    return render(
        request,
        "coordinator/student_result.html",
        {
            "attempt": attempt,
            "questions": questions,
            "question_reviews": question_reviews,
        }
    )



from io import BytesIO
import os

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import get_object_or_404

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

from .models import (
    Quiz,
    Attempt,
    AttemptQuestion,
    StudentAnswer,
)


# ============================================================
# D-CDR COLOURS
# ============================================================

DCDR_BLUE = "102B4E"
DCDR_LIGHT_BLUE = "EAF1F8"

DCDR_GREEN = "16734B"
DCDR_LIGHT_GREEN = "EDF7F2"

DCDR_RED = "B42318"
DCDR_LIGHT_RED = "FDECEC"

DCDR_GREY = "526176"
DCDR_LIGHT_GREY = "F7F9FC"

DCDR_BORDER = "D9E1EB"
DCDR_WHITE = "FFFFFF"


# ============================================================
# LOGO
# ============================================================

def get_dcdr_logo_path():

    return os.path.join(
        settings.BASE_DIR,
        "static",
        "images",
        "dcdr-logo.png"
    )


# ============================================================
# WORD DOCUMENT HELPERS
# ============================================================

def set_cell_shading(cell, fill):

    tc_pr = cell._tc.get_or_add_tcPr()

    shd = tc_pr.find(
        qn("w:shd")
    )

    if shd is None:

        shd = OxmlElement("w:shd")

        tc_pr.append(shd)

    shd.set(
        qn("w:fill"),
        fill
    )


def set_cell_border(
    cell,
    color=DCDR_BORDER,
    size="6"
):

    tc = cell._tc

    tc_pr = tc.get_or_add_tcPr()

    tc_borders = tc_pr.first_child_found_in(
        "w:tcBorders"
    )

    if tc_borders is None:

        tc_borders = OxmlElement(
            "w:tcBorders"
        )

        tc_pr.append(
            tc_borders
        )

    for edge in (
        "top",
        "left",
        "bottom",
        "right"
    ):

        tag = f"w:{edge}"

        element = tc_borders.find(
            qn(tag)
        )

        if element is None:

            element = OxmlElement(
                tag
            )

            tc_borders.append(
                element
            )

        element.set(
            qn("w:val"),
            "single"
        )

        element.set(
            qn("w:sz"),
            size
        )

        element.set(
            qn("w:space"),
            "0"
        )

        element.set(
            qn("w:color"),
            color
        )


def set_cell_margins(
    cell,
    top=100,
    start=100,
    bottom=100,
    end=100
):

    tc = cell._tc

    tc_pr = tc.get_or_add_tcPr()

    tc_mar = tc_pr.first_child_found_in(
        "w:tcMar"
    )

    if tc_mar is None:

        tc_mar = OxmlElement(
            "w:tcMar"
        )

        tc_pr.append(
            tc_mar
        )

    for margin, value in (
        ("top", top),
        ("start", start),
        ("bottom", bottom),
        ("end", end),
    ):

        node = tc_mar.find(
            qn(f"w:{margin}")
        )

        if node is None:

            node = OxmlElement(
                f"w:{margin}"
            )

            tc_mar.append(
                node
            )

        node.set(
            qn("w:w"),
            str(value)
        )

        node.set(
            qn("w:type"),
            "dxa"
        )


def format_cell_text(
    cell,
    bold=False,
    size=9,
    color=DCDR_GREY,
    alignment=WD_ALIGN_PARAGRAPH.LEFT
):

    for paragraph in cell.paragraphs:

        paragraph.alignment = alignment

        for run in paragraph.runs:

            run.font.name = "Aptos"

            run.font.size = Pt(
                size
            )

            run.font.bold = bold

            run.font.color.rgb = (
                RGBColor.from_string(
                    color
                )
            )


def add_table_header(
    table,
    headers
):

    row = table.rows[0]

    for cell, heading in zip(
        row.cells,
        headers
    ):

        cell.text = heading

        set_cell_shading(
            cell,
            DCDR_BLUE
        )

        set_cell_border(
            cell,
            DCDR_BLUE
        )

        set_cell_margins(
            cell,
            top=120,
            bottom=120
        )

        format_cell_text(
            cell,
            bold=True,
            size=8.5,
            color=DCDR_WHITE,
            alignment=WD_ALIGN_PARAGRAPH.CENTER
        )

        cell.vertical_alignment = (
            WD_CELL_VERTICAL_ALIGNMENT.CENTER
        )


def setup_document(
    document
):

    section = document.sections[0]

    section.top_margin = Inches(
        0.55
    )

    section.bottom_margin = Inches(
        0.55
    )

    section.left_margin = Inches(
        0.65
    )

    section.right_margin = Inches(
        0.65
    )

    normal = document.styles[
        "Normal"
    ]

    normal.font.name = "Aptos"

    normal.font.size = Pt(9)

    normal.font.color.rgb = (
        RGBColor.from_string(
            DCDR_GREY
        )
    )


# ============================================================
# HEADER
# ============================================================

def add_document_header(
    document,
    course,
    quiz,
    document_title
):

    logo_path = get_dcdr_logo_path()

    header_table = document.add_table(
        rows=1,
        cols=2
    )

    header_table.autofit = False

    header_table.columns[0].width = Inches(
        1.15
    )

    header_table.columns[1].width = Inches(
        5.9
    )

    left = header_table.cell(
        0,
        0
    )

    right = header_table.cell(
        0,
        1
    )

    left.vertical_alignment = (
        WD_CELL_VERTICAL_ALIGNMENT.CENTER
    )

    right.vertical_alignment = (
        WD_CELL_VERTICAL_ALIGNMENT.CENTER
    )

    # Remove header table borders

    for cell in header_table.rows[0].cells:

        set_cell_border(
            cell,
            DCDR_WHITE,
            size="0"
        )


    # LOGO

    if os.path.exists(
        logo_path
    ):

        paragraph = left.paragraphs[0]

        paragraph.alignment = (
            WD_ALIGN_PARAGRAPH.LEFT
        )

        run = paragraph.add_run()

        run.add_picture(
            logo_path,
            width=Inches(0.85)
        )

    else:

        left.text = "D-CDR"

        format_cell_text(
            left,
            bold=True,
            size=16,
            color=DCDR_BLUE
        )


    # PORTAL NAME

    paragraph = right.paragraphs[0]

    paragraph.alignment = (
        WD_ALIGN_PARAGRAPH.LEFT
    )

    run = paragraph.add_run(
        "D-CDR CBT PORTAL"
    )

    run.font.name = "Aptos Display"

    run.font.bold = True

    run.font.size = Pt(
        18
    )

    run.font.color.rgb = (
        RGBColor.from_string(
            DCDR_BLUE
        )
    )


    # SUBTITLE

    paragraph = right.add_paragraph()

    paragraph.paragraph_format.space_before = Pt(
        0
    )

    paragraph.paragraph_format.space_after = Pt(
        1
    )

    run = paragraph.add_run(
        "DIGITAL EXAMINATION & ASSESSMENT SYSTEM"
    )

    run.font.size = Pt(
        8
    )

    run.font.bold = True

    run.font.color.rgb = (
        RGBColor.from_string(
            DCDR_GREY
        )
    )


    # DOCUMENT TYPE

    paragraph = right.add_paragraph()

    paragraph.paragraph_format.space_before = Pt(
        0
    )

    paragraph.paragraph_format.space_after = Pt(
        0
    )

    run = paragraph.add_run(
        document_title
    )

    run.font.size = Pt(
        10
    )

    run.font.bold = True

    run.font.color.rgb = (
        RGBColor.from_string(
            DCDR_GREEN
        )
    )


    document.add_paragraph()


    # COURSE INFORMATION BAR

    course_table = document.add_table(
        rows=1,
        cols=2
    )

    course_table.autofit = False

    course_table.columns[0].width = Inches(
        4.8
    )

    course_table.columns[1].width = Inches(
        2.25
    )

    course_cell = course_table.cell(
        0,
        0
    )

    code_cell = course_table.cell(
        0,
        1
    )

    course_cell.text = (
        f"COURSE\n{course.title}"
    )

    code_cell.text = (
        f"COURSE CODE\n{course.code}"
    )


    for cell in course_table.rows[0].cells:

        set_cell_shading(
            cell,
            DCDR_LIGHT_BLUE
        )

        set_cell_border(
            cell,
            DCDR_BORDER
        )

        set_cell_margins(
            cell,
            top=130,
            bottom=130
        )


    format_cell_text(
        course_cell,
        size=9,
        color=DCDR_BLUE
    )

    format_cell_text(
        code_cell,
        size=9,
        color=DCDR_BLUE,
        alignment=WD_ALIGN_PARAGRAPH.CENTER
    )


    document.add_paragraph()


# ============================================================
# FOOTER
# ============================================================

def add_document_footer(
    document
):

    section = document.sections[0]

    footer = section.footer

    paragraph = footer.paragraphs[0]

    paragraph.alignment = (
        WD_ALIGN_PARAGRAPH.CENTER
    )

    run = paragraph.add_run(
        "D-CDR CBT Portal  •  Official Examination Document"
    )

    run.font.name = "Aptos"

    run.font.size = Pt(
        8
    )

    run.font.color.rgb = (
        RGBColor.from_string(
            DCDR_GREY
        )
    )


# ============================================================
# SECTION HEADING
# ============================================================

def add_section_heading(
    document,
    text
):

    paragraph = document.add_paragraph()

    paragraph.paragraph_format.space_before = Pt(
        8
    )

    paragraph.paragraph_format.space_after = Pt(
        5
    )

    run = paragraph.add_run(
        text
    )

    run.font.name = "Aptos Display"

    run.font.bold = True

    run.font.size = Pt(
        12
    )

    run.font.color.rgb = (
        RGBColor.from_string(
            DCDR_BLUE
        )
    )

    return paragraph


# ============================================================
# INFORMATION TABLE
# ============================================================

def add_info_table(
    document,
    rows
):

    table = document.add_table(
        rows=0,
        cols=2
    )

    table.autofit = False

    table.columns[0].width = Inches(
        2.1
    )

    table.columns[1].width = Inches(
        4.95
    )


    for label, value in rows:

        cells = table.add_row().cells

        cells[0].text = label

        cells[1].text = value


        set_cell_shading(
            cells[0],
            DCDR_LIGHT_GREY
        )


        for cell in cells:

            set_cell_border(
                cell,
                DCDR_BORDER
            )

            set_cell_margins(
                cell,
                top=100,
                bottom=100
            )


        format_cell_text(
            cells[0],
            bold=True,
            size=9,
            color=DCDR_BLUE
        )

        format_cell_text(
            cells[1],
            size=9,
            color=DCDR_GREY
        )


    return table


# ============================================================
# SCORE BOX
# ============================================================

def add_score_box(
    document,
    score,
    position
):

    table = document.add_table(
        rows=1,
        cols=2
    )

    table.autofit = False

    table.columns[0].width = Inches(
        3.5
    )

    table.columns[1].width = Inches(
        3.55
    )


    score_cell = table.cell(
        0,
        0
    )

    position_cell = table.cell(
        0,
        1
    )


    score_cell.text = (
        f"SCORE\n{score}"
    )

    position_cell.text = (
        f"LEADERSHIP POSITION\n{position}"
    )


    set_cell_shading(
        score_cell,
        DCDR_LIGHT_BLUE
    )

    set_cell_shading(
        position_cell,
        DCDR_LIGHT_GREEN
    )


    for cell in (
        score_cell,
        position_cell
    ):

        set_cell_border(
            cell,
            DCDR_BORDER
        )

        set_cell_margins(
            cell,
            top=160,
            bottom=160
        )


    format_cell_text(
        score_cell,
        bold=True,
        size=14,
        color=DCDR_BLUE,
        alignment=WD_ALIGN_PARAGRAPH.CENTER
    )

    format_cell_text(
        position_cell,
        bold=True,
        size=14,
        color=DCDR_GREEN,
        alignment=WD_ALIGN_PARAGRAPH.CENTER
    )


    document.add_paragraph()


# ============================================================
# ORDINAL POSITION
# ============================================================

def ordinal(
    number
):

    if number == "N/A":
        return "N/A"

    if 10 <= number % 100 <= 20:

        suffix = "th"

    else:

        suffix = {
            1: "st",
            2: "nd",
            3: "rd",
        }.get(
            number % 10,
            "th"
        )

    return f"{number}{suffix}"


# ============================================================
# GET STUDENT POSITION
# ============================================================

def get_attempt_position(
    attempt
):

    attempts = list(
        Attempt.objects
        .filter(
            quiz=attempt.quiz,
            is_submitted=True
        )
        .order_by(
            "-score",
            "submitted_at"
        )
        .values_list(
            "id",
            flat=True
        )
    )

    try:

        return attempts.index(
            attempt.id
        ) + 1

    except ValueError:

        return "N/A"


# ============================================================
# BUILD INDIVIDUAL RESULT DOCUMENT
# ============================================================

def build_result_document(
    attempt
):

    document = Document()

    setup_document(
        document
    )

    course = attempt.quiz.course

    position = get_attempt_position(
        attempt
    )


    # HEADER

    add_document_header(
        document,
        course,
        attempt.quiz,
        "STUDENT EXAMINATION RESULT"
    )


    # ========================================================
    # EXAMINATION INFORMATION
    # ========================================================

    add_section_heading(
        document,
        "EXAMINATION INFORMATION"
    )

    add_info_table(
        document,
        [
            (
                "Examination",
                attempt.quiz.title
            ),
            (
                "Quiz Code",
                attempt.quiz.code
            ),
            (
                "Course",
                course.title
            ),
            (
                "Course Code",
                course.code
            ),
        ]
    )


    # ========================================================
    # STUDENT INFORMATION
    # ========================================================

    add_section_heading(
        document,
        "STUDENT INFORMATION"
    )

    add_info_table(
        document,
        [
            (
                "Student Name",
                attempt.student.full_name
            ),
            (
                "Department",
                attempt.student.department
            ),
            (
                "WhatsApp Number",
                attempt.student.whatsapp_number
            ),
            (
                "Submitted",
                (
                    attempt.submitted_at.strftime(
                        "%d %B %Y, %I:%M %p"
                    )
                    if attempt.submitted_at
                    else "Not available"
                )
            ),
        ]
    )


    document.add_paragraph()


    # ========================================================
    # SCORE / POSITION
    # ========================================================

    add_score_box(
        document,
        attempt.score,
        ordinal(position)
    )


    # ========================================================
    # PASS / FAIL STATUS
    # ========================================================

    passed = (
        attempt.score >= attempt.quiz.pass_mark
    )

    status_table = document.add_table(
        rows=1,
        cols=1
    )

    status_cell = status_table.cell(
        0,
        0
    )

    if passed:

        status_cell.text = (
            f"STATUS: PASSED  •  "
            f"Pass Mark: {attempt.quiz.pass_mark}"
        )

        set_cell_shading(
            status_cell,
            DCDR_LIGHT_GREEN
        )

        status_color = DCDR_GREEN

    else:

        status_cell.text = (
            f"STATUS: BELOW PASS MARK  •  "
            f"Pass Mark: {attempt.quiz.pass_mark}"
        )

        set_cell_shading(
            status_cell,
            DCDR_LIGHT_RED
        )

        status_color = DCDR_RED


    set_cell_border(
        status_cell,
        DCDR_BORDER
    )

    set_cell_margins(
        status_cell,
        top=130,
        bottom=130
    )

    format_cell_text(
        status_cell,
        bold=True,
        size=10,
        color=status_color,
        alignment=WD_ALIGN_PARAGRAPH.CENTER
    )


    # ========================================================
    # QUESTION REVIEW
    # ========================================================

    add_section_heading(
        document,
        "QUESTION REVIEW"
    )


    attempt_questions = (
        AttemptQuestion.objects
        .filter(
            attempt=attempt
        )
        .select_related(
            "question"
        )
        .prefetch_related(
            "question__options"
        )
        .order_by(
            "position"
        )
    )


    answers = {
        answer.question_id:
        answer.selected_option

        for answer in (
            StudentAnswer.objects
            .filter(
                attempt=attempt
            )
            .select_related(
                "selected_option"
            )
        )
    }


    for number, item in enumerate(
        attempt_questions,
        start=1
    ):

        question = item.question

        selected = answers.get(
            question.id
        )

        correct_option = (
            question.options
            .filter(
                is_correct=True
            )
            .first()
        )


        # QUESTION

        paragraph = document.add_paragraph()

        paragraph.paragraph_format.space_before = Pt(
            7
        )

        paragraph.paragraph_format.space_after = Pt(
            4
        )

        run = paragraph.add_run(
            f"{number}. {question.text}"
        )

        run.font.name = "Aptos"

        run.font.bold = True

        run.font.size = Pt(
            10
        )

        run.font.color.rgb = (
            RGBColor.from_string(
                DCDR_BLUE
            )
        )


        # OPTIONS

        for option in question.options.all():

            paragraph = document.add_paragraph()

            paragraph.paragraph_format.left_indent = Inches(
                0.2
            )

            paragraph.paragraph_format.space_after = Pt(
                2
            )

            prefix = (
                f"{option.label}. "
                if option.label
                else ""
            )

            run = paragraph.add_run(
                f"{prefix}{option.text}"
            )

            run.font.size = Pt(
                9
            )

            if option.is_correct:

                run.font.bold = True

                run.font.color.rgb = (
                    RGBColor.from_string(
                        DCDR_GREEN
                    )
                )


        # STUDENT ANSWER

        selected_text = (
            f"{selected.label}. "
            if selected
            and selected.label
            else ""
        )

        selected_text += (
            selected.text
            if selected
            else "Not answered"
        )

        paragraph = document.add_paragraph()

        run = paragraph.add_run(
            f"Student's Answer: {selected_text}"
        )

        run.font.size = Pt(
            9
        )

        run.font.bold = True


        # CORRECT ANSWER

        correct_text = (
            f"{correct_option.label}. "
            if correct_option
            and correct_option.label
            else ""
        )

        correct_text += (
            correct_option.text
            if correct_option
            else "Not available"
        )

        paragraph = document.add_paragraph()

        run = paragraph.add_run(
            f"Correct Answer: {correct_text}"
        )

        run.font.size = Pt(
            9
        )

        run.font.bold = True

        run.font.color.rgb = (
            RGBColor.from_string(
                DCDR_GREEN
            )
        )


        # STATUS

        is_correct = (
            selected is not None
            and selected.is_correct
        )

        paragraph = document.add_paragraph()

        run = paragraph.add_run(
            "Status: "
            + (
                "CORRECT"
                if is_correct
                else "INCORRECT"
            )
        )

        run.font.bold = True

        run.font.size = Pt(
            9
        )

        run.font.color.rgb = (
            RGBColor.from_string(
                DCDR_GREEN
                if is_correct
                else DCDR_RED
            )
        )


    # FOOTER

    add_document_footer(
        document
    )

    return document


# ============================================================
# DOWNLOAD INDIVIDUAL RESULT
# ============================================================

@login_required
def download_student_result(
    request,
    token
):

    attempt = get_object_or_404(
        Attempt.objects.select_related(
            "quiz",
            "student",
            "quiz__course"
        ),
        token=token,
        is_submitted=True,
        quiz__course__created_by=request.user
    )

    document = build_result_document(
        attempt
    )

    buffer = BytesIO()

    document.save(
        buffer
    )

    buffer.seek(0)

    filename = (
        f"{attempt.student.full_name}_"
        f"{attempt.quiz.code}_result.docx"
    ).replace(
        " ",
        "_"
    )

    response = HttpResponse(
        buffer.getvalue(),
        content_type=(
            "application/vnd.openxmlformats-officedocument."
            "wordprocessingml.document"
        )
    )

    response["Content-Disposition"] = (
        f'attachment; filename="{filename}"'
    )

    return response


# ============================================================
# DOWNLOAD ALL QUIZ RESULTS
# ============================================================

@login_required
def download_quiz_results(
    request,
    quiz_id
):

    quiz = get_object_or_404(
        Quiz.objects.select_related(
            "course"
        ),
        pk=quiz_id,
        course__created_by=request.user
    )


    # ========================================================
    # LEADERSHIP ORDER
    # ========================================================

    attempts = list(
        Attempt.objects
        .filter(
            quiz=quiz,
            is_submitted=True
        )
        .select_related(
            "student"
        )
        .order_by(
            "-score",
            "submitted_at"
        )
    )


    # ========================================================
    # PERFORMANCE STATISTICS
    # ========================================================

    total_students = len(
        attempts
    )


    passed_students = sum(
        1
        for attempt in attempts
        if attempt.score >= quiz.pass_mark
    )


    below_pass_mark = sum(
        1
        for attempt in attempts
        if attempt.score < quiz.pass_mark
    )


    if total_students:

        pass_rate = (
            passed_students
            / total_students
        ) * 100

        failure_rate = (
            below_pass_mark
            / total_students
        ) * 100

    else:

        pass_rate = 0

        failure_rate = 0


    # ========================================================
    # DOCUMENT
    # ========================================================

    document = Document()

    setup_document(
        document
    )


    # HEADER

    add_document_header(
        document,
        quiz.course,
        quiz,
        "EXAMINATION RESULTS"
    )


    # ========================================================
    # EXAMINATION SUMMARY
    # ========================================================

    add_section_heading(
        document,
        "EXAMINATION SUMMARY"
    )

    add_info_table(
        document,
        [
            (
                "Examination",
                quiz.title
            ),
            (
                "Quiz Code",
                quiz.code
            ),
            (
                "Course",
                quiz.course.title
            ),
            (
                "Course Code",
                quiz.course.code
            ),
            (
                "Pass Mark",
                str(quiz.pass_mark)
            ),
            (
                "Total Students",
                str(total_students)
            ),
        ]
    )


    document.add_paragraph()


    # ========================================================
    # PERFORMANCE SUMMARY
    # ========================================================

    add_section_heading(
        document,
        "PERFORMANCE SUMMARY"
    )


    performance_table = document.add_table(
        rows=2,
        cols=4
    )

    performance_table.autofit = False


    performance_headers = [
        "TOTAL STUDENTS",
        "PASSED",
        "BELOW PASS MARK",
        "PASS RATE"
    ]


    performance_values = [
        str(total_students),
        str(passed_students),
        str(below_pass_mark),
        f"{pass_rate:.1f}%"
    ]


    # Header

    for cell, heading in zip(
        performance_table.rows[0].cells,
        performance_headers
    ):

        cell.text = heading

        set_cell_shading(
            cell,
            DCDR_BLUE
        )

        set_cell_border(
            cell,
            DCDR_BLUE
        )

        set_cell_margins(
            cell,
            top=140,
            bottom=140
        )

        format_cell_text(
            cell,
            bold=True,
            size=8,
            color=DCDR_WHITE,
            alignment=WD_ALIGN_PARAGRAPH.CENTER
        )


    # Values

    for index, (
        cell,
        value
    ) in enumerate(
        zip(
            performance_table.rows[1].cells,
            performance_values
        )
    ):

        cell.text = value

        set_cell_border(
            cell,
            DCDR_BORDER
        )

        set_cell_margins(
            cell,
            top=160,
            bottom=160
        )


        if index == 2:

            color = DCDR_RED

            background = DCDR_LIGHT_RED

        elif index == 1:

            color = DCDR_GREEN

            background = DCDR_LIGHT_GREEN

        else:

            color = DCDR_BLUE

            background = DCDR_LIGHT_BLUE


        set_cell_shading(
            cell,
            background
        )

        format_cell_text(
            cell,
            bold=True,
            size=13,
            color=color,
            alignment=WD_ALIGN_PARAGRAPH.CENTER
        )


    document.add_paragraph()


    # FAILURE RATE

    paragraph = document.add_paragraph()

    paragraph.alignment = (
        WD_ALIGN_PARAGRAPH.CENTER
    )

    run = paragraph.add_run(
        f"Below Pass Mark Rate: "
        f"{failure_rate:.1f}%"
    )

    run.font.name = "Aptos"

    run.font.size = Pt(
        9
    )

    run.font.bold = True

    run.font.color.rgb = (
        RGBColor.from_string(
            DCDR_RED
        )
    )


    document.add_paragraph()


    # ========================================================
    # LEADERSHIP BOARD
    # ========================================================

    add_section_heading(
        document,
        "LEADERSHIP BOARD"
    )


    leaderboard_table = document.add_table(
        rows=1,
        cols=6
    )

    leaderboard_table.style = (
        "Table Grid"
    )


    leaderboard_headers = [
        "POSITION",
        "STUDENT NAME",
        "WHATSAPP NUMBER",
        "DEPARTMENT",
        "SCORE",
        "STATUS"
    ]


    add_table_header(
        leaderboard_table,
        leaderboard_headers
    )


    for position, attempt in enumerate(
        attempts,
        start=1
    ):

        cells = (
            leaderboard_table
            .add_row()
            .cells
        )


        cells[0].text = ordinal(
            position
        )

        cells[1].text = (
            attempt.student.full_name
        )

        cells[2].text = (
            attempt.student.whatsapp_number
        )

        cells[3].text = (
            attempt.student.department
        )

        cells[4].text = str(
            attempt.score
        )


        # STATUS

        if attempt.score >= quiz.pass_mark:

            cells[5].text = (
                "PASSED"
            )

            status_color = DCDR_GREEN

            status_background = (
                DCDR_LIGHT_GREEN
            )

        else:

            cells[5].text = (
                "BELOW PASS MARK"
            )

            status_color = DCDR_RED

            status_background = (
                DCDR_LIGHT_RED
            )


        # Format row

        for cell in cells:

            set_cell_border(
                cell,
                DCDR_BORDER
            )

            set_cell_margins(
                cell
            )

            format_cell_text(
                cell,
                size=8.5,
                color=DCDR_GREY
            )


        # Highlight first position

        if position == 1:

            for cell in cells:

                set_cell_shading(
                    cell,
                    "FFF8E7"
                )

                format_cell_text(
                    cell,
                    bold=True,
                    size=8.5,
                    color=DCDR_BLUE
                )


        # Status colour

        set_cell_shading(
            cells[5],
            status_background
        )

        format_cell_text(
            cells[5],
            bold=True,
            size=8.5,
            color=status_color,
            alignment=WD_ALIGN_PARAGRAPH.CENTER
        )


    document.add_paragraph()


    # ========================================================
    # PASS MARK EXPLANATION
    # ========================================================

    paragraph = document.add_paragraph()

    run = paragraph.add_run(
        f"Pass Mark: {quiz.pass_mark}. "
        f"Students who scored "
        f"{quiz.pass_mark} or above "
        f"are classified as Passed. "
        f"Students who scored below "
        f"{quiz.pass_mark} are classified "
        f"as Below Pass Mark."
    )

    run.font.name = "Aptos"

    run.font.size = Pt(
        8
    )

    run.font.italic = True

    run.font.color.rgb = (
        RGBColor.from_string(
            DCDR_GREY
        )
    )


    # ========================================================
    # FOOTER
    # ========================================================

    add_document_footer(
        document
    )


    # ========================================================
    # SAVE DOCUMENT
    # ========================================================

    buffer = BytesIO()

    document.save(
        buffer
    )

    buffer.seek(0)


    filename = (
        f"{quiz.code}_results.docx"
    )


    response = HttpResponse(
        buffer.getvalue(),
        content_type=(
            "application/vnd.openxmlformats-officedocument."
            "wordprocessingml.document"
        )
    )


    response["Content-Disposition"] = (
        f'attachment; filename="{filename}"'
    )


    return response
