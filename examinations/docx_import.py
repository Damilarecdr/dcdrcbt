
import re
from docx import Document
from docx.oxml.ns import qn


# =====================================================
# REGULAR EXPRESSIONS
# =====================================================

QUESTION_RE = re.compile(
    r"^\s*(\d+)[.)]\s*(.*)$"
)

OPTION_RE = re.compile(
    r"^\s*([A-H])[.)]\s*(.*)$",
    re.I
)

ANSWER_RE = re.compile(
    r"^\s*(?:correct\s*answer|answer)\s*:\s*([A-H])\s*$",
    re.I
)


# =====================================================
# XML UTILITIES
# =====================================================

def local_name(element):
    return element.tag.split("}")[-1]


def children(element, name):
    return [
        child for child in element
        if local_name(child) == name
    ]


def first_child(element, name):
    found = children(element, name)
    return found[0] if found else None


def xml_text(element):
    if element is None:
        return ""

    return "".join(
        node.text or ""
        for node in element.iter()
        if local_name(node) == "t"
    )


# =====================================================
# OMML TO LATEX CONVERSION
# =====================================================

def omml_to_latex(element):
    """
    Convert common Microsoft Word OMML equations
    into MathJax-compatible LaTeX.
    """

    if element is None:
        return ""

    tag = local_name(element)

    # Mathematical text runs
    if tag == "r":
        return xml_text(element)

    # Fractions
    if tag == "f":
        num = omml_to_latex(first_child(element, "num"))
        den = omml_to_latex(first_child(element, "den"))

        return r"\frac{" + num + "}{" + den + "}"

    # Superscript
    if tag == "sSup":
        base = omml_to_latex(first_child(element, "e"))
        sup = omml_to_latex(first_child(element, "sup"))

        return "{" + base + "}^{" + sup + "}"

    # Subscript
    if tag == "sSub":
        base = omml_to_latex(first_child(element, "e"))
        sub = omml_to_latex(first_child(element, "sub"))

        return "{" + base + "}_{" + sub + "}"

    # Subscript and superscript
    if tag == "sSubSup":
        base = omml_to_latex(first_child(element, "e"))
        sub = omml_to_latex(first_child(element, "sub"))
        sup = omml_to_latex(first_child(element, "sup"))

        return "{" + base + "}_{" + sub + "}^{" + sup + "}"

    # Square root and nth root
    if tag == "rad":
        expression = omml_to_latex(
            first_child(element, "e")
        )

        properties = first_child(element, "radPr")
        degree = ""

        if properties is not None:
            degree_element = first_child(properties, "deg")

            if degree_element is not None:
                degree = omml_to_latex(degree_element)

        if degree.strip() and degree.strip() != "2":
            return r"\sqrt[" + degree + "]{" + expression + "}"

        return r"\sqrt{" + expression + "}"

    # Mathematical delimiters
    if tag == "d":
        expression = omml_to_latex(
            first_child(element, "e")
        )

        properties = first_child(element, "dPr")

        begin = "("
        end = ")"

        if properties is not None:
            begin_element = first_child(properties, "begChr")
            end_element = first_child(properties, "endChr")

            if begin_element is not None:
                begin = begin_element.get(qn("m:val"), "(")

            if end_element is not None:
                end = end_element.get(qn("m:val"), ")")

        return (
            r"\left" + begin
            + expression
            + r"\right" + end
        )

    # N-ary operators
    if tag == "nary":
        properties = first_child(element, "naryPr")

        operator = "∑"

        if properties is not None:
            chr_element = first_child(properties, "chr")

            if chr_element is not None:
                operator = chr_element.get(qn("m:val"), "∑")

        operators = {
            "∑": r"\sum",
            "∫": r"\int",
            "∬": r"\iint",
            "∭": r"\iiint",
            "∮": r"\oint",
            "∏": r"\prod",
            "⋃": r"\bigcup",
            "⋂": r"\bigcap",
        }

        operator = operators.get(operator, operator)

        lower = omml_to_latex(first_child(element, "sub"))
        upper = omml_to_latex(first_child(element, "sup"))
        body = omml_to_latex(first_child(element, "e"))

        if lower:
            operator += "_{" + lower + "}"

        if upper:
            operator += "^{" + upper + "}"

        return operator + " " + body

    # Matrix
    if tag == "m":
        rows = []

        for row in children(element, "mr"):
            cells = [
                omml_to_latex(cell)
                for cell in children(row, "e")
            ]

            rows.append(" & ".join(cells))

        return (
            r"\begin{matrix}"
            + r" \\ ".join(rows)
            + r"\end{matrix}"
        )

    # Accent
    if tag == "acc":
        expression = omml_to_latex(first_child(element, "e"))
        properties = first_child(element, "accPr")

        accent = "^"

        if properties is not None:
            char_element = first_child(properties, "chr")

            if char_element is not None:
                accent = char_element.get(qn("m:val"), "^")

        accent_map = {
            "^": r"\hat",
            "ˇ": r"\check",
            "˜": r"\tilde",
            "→": r"\vec",
            "¯": r"\bar",
            "˙": r"\dot",
            "¨": r"\ddot",
        }

        command = accent_map.get(accent, r"\hat")

        return command + "{" + expression + "}"

    # Overbar
    if tag == "bar":
        expression = omml_to_latex(first_child(element, "e"))
        return r"\overline{" + expression + "}"

    # Mathematical function
    if tag == "func":
        function = omml_to_latex(first_child(element, "fName"))
        argument = omml_to_latex(first_child(element, "e"))

        return function + " " + argument

    # Lower limit
    if tag == "limLow":
        base = omml_to_latex(first_child(element, "e"))
        limit = omml_to_latex(first_child(element, "lim"))

        return r"\underset{" + limit + r"}{" + base + "}"

    # Upper limit
    if tag == "limUpp":
        base = omml_to_latex(first_child(element, "e"))
        limit = omml_to_latex(first_child(element, "lim"))

        return r"\overset{" + limit + r"}{" + base + "}"

    # Process nested elements.
    # Skip formatting/property nodes.
    ignored = {
        "fPr", "sSupPr", "sSubPr", "sSubSupPr",
        "radPr", "dPr", "naryPr", "accPr",
        "barPr", "limLowPr", "limUppPr",
        "funcPr", "mPr", "rPr", "ctrlPr",
        "oMathParaPr"
    }

    return "".join(
        omml_to_latex(child)
        for child in element
        if local_name(child) not in ignored
    )


# =====================================================
# PARAGRAPH EXTRACTION
# =====================================================

def paragraph_to_text(paragraph):
    """
    Extract text and Word equations in document order.
    """

    result = []

    for child in paragraph._p:

        tag = local_name(child)

        if tag in ("r", "hyperlink"):
            result.append(xml_text(child))

        elif tag == "oMath":
            equation = omml_to_latex(child)

            if equation:
                result.append(r"\(" + equation + r"\)")

        elif tag == "oMathPara":
            equation = omml_to_latex(child)

            if equation:
                result.append(r"\[" + equation + r"\]")

    return "".join(result).strip()


# =====================================================
# READ DOCUMENT PARAGRAPHS AND TABLES
# =====================================================

def iter_document_paragraphs(container):
    """
    Read paragraphs in document order, including tables.
    """

    from docx.text.paragraph import Paragraph
    from docx.table import Table

    for child in container.element.body:

        tag = local_name(child)

        if tag == "p":
            yield Paragraph(child, container)

        elif tag == "tbl":
            table = Table(child, container)

            for row in table.rows:
                for cell in row.cells:
                    yield from iter_document_paragraphs(cell)


# =====================================================
# QUESTION VALIDATION
# =====================================================

def validate_question(question):

    labels = [
        option["label"]
        for option in question["options"]
    ]

    if not question["text"].strip():
        return "Question text is empty."

    if len(labels) != len(set(labels)):
        return "Duplicate option labels found."

    if len(question["options"]) < 2:
        return "At least two options are required."

    if question["answer"] not in labels:
        return "Correct answer is missing or invalid."

    return ""


# =====================================================
# MAIN DOCX IMPORTER
# =====================================================

def parse_docx(uploaded_file):

    doc = Document(uploaded_file)

    lines = []

    for paragraph in iter_document_paragraphs(doc):

        text = paragraph_to_text(paragraph)

        if text.strip():
            lines.append(text.strip())

    questions = []

    current = None
    current_target = None

    for line in lines:

        question_match = QUESTION_RE.match(line)
        option_match = OPTION_RE.match(line)
        answer_match = ANSWER_RE.match(line)

        # ---------------------------------------------
        # NEW QUESTION
        # ---------------------------------------------

        if question_match:

            if current is not None:
                questions.append(current)

            current = {
                "text": question_match.group(2).strip(),
                "options": [],
                "answer": "",
                "warning": ""
            }

            current_target = "question"

        # ---------------------------------------------
        # NEW OPTION
        # ---------------------------------------------

        elif current is not None and option_match:

            current["options"].append({
                "label": option_match.group(1).upper(),
                "text": option_match.group(2).strip()
            })

            current_target = len(current["options"]) - 1

        # ---------------------------------------------
        # CORRECT ANSWER
        # ---------------------------------------------

        elif current is not None and answer_match:

            current["answer"] = answer_match.group(1).upper()

            current_target = None

        # ---------------------------------------------
        # CONTINUATION
        # ---------------------------------------------

        elif current is not None:

            if current_target == "question":

                current["text"] += "\n" + line

            elif isinstance(current_target, int):

                current["options"][current_target]["text"] += (
                    "\n" + line
                )

            else:

                current["warning"] = (
                    "Unrecognized content after the answer. "
                    "Please review the document."
                )

    if current is not None:
        questions.append(current)

    # ---------------------------------------------
    # VALIDATE ALL QUESTIONS
    # ---------------------------------------------

    for question in questions:

        question["warning"] = validate_question(question)

    return questions
