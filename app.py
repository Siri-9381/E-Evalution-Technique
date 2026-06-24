
import os
import functools
from flask import (
    Flask, request, redirect, url_for,
    make_response, render_template, send_from_directory
)
from app.models.db_config import get_session
from app.controllers import admin_controller as AC
from app.controllers import student_controller as SC
from app.models import student_model

# ─── App Factory ─────────────────────────────────────────────────────────────
app = Flask(
    __name__,
    template_folder="app/views",
    static_folder="app/static"
)
app.secret_key = os.urandom(24)

ADMIN_COOKIE   = "admin_token"
STUDENT_COOKIE = "student_token"


# ─── Auth Guards ──────────────────────────────────────────────────────────────

def admin_required(fn):
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        token = request.cookies.get(ADMIN_COOKIE)
        sess  = get_session(token)
        if not sess or sess.get("role") != "admin":
            return redirect(url_for("admin_login_page"))
        return fn(*args, session=sess, **kwargs)
    return wrapper


def student_required(fn):
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        token = request.cookies.get(STUDENT_COOKIE)
        sess  = get_session(token)
        if not sess or sess.get("role") != "student":
            return redirect(url_for("student_login_page"))
        return fn(*args, session=sess, **kwargs)
    return wrapper


def flash_redirect(response_obj, url, message, mtype="success"):
    resp = make_response(redirect(url))
    resp.set_cookie("flash_msg",  message, max_age=5)
    resp.set_cookie("flash_type", mtype,   max_age=5)
    return resp


def get_flash():
    msg   = request.cookies.get("flash_msg",  "")
    mtype = request.cookies.get("flash_type", "info")
    return msg, mtype


# ─── Root ─────────────────────────────────────────────────────────────────────

@app.route("/index")
def index():
    return render_template("shared/index.html")


# ══════════════════════════════════════════════════════════════════════════════
# ADMIN ROUTES
# ══════════════════════════════════════════════════════════════════════════════

@app.route("/admin/login", methods=["GET", "POST"])
def admin_login_page():
    error = ""
    if request.method == "POST":
        ok, msg, token = AC.login(
            request.form.get("username", ""),
            request.form.get("password", "")
        )
        if ok:
            resp = make_response(redirect(url_for("admin_dashboard")))
            resp.set_cookie(ADMIN_COOKIE, token, httponly=True, max_age=3600)
            return resp
        error = msg
    return render_template("admin/login.html", error=error)


@app.route("/admin/logout")
def admin_logout():
    token = request.cookies.get(ADMIN_COOKIE)
    AC.logout(token)
    resp = make_response(redirect(url_for("index")))
    resp.delete_cookie(ADMIN_COOKIE)
    return resp


@app.route("/admin/dashboard")
@admin_required
def admin_dashboard(session):
    stats = AC.dashboard_data()
    msg, mtype = get_flash()
    resp = make_response(render_template(
        "admin/dashboard.html", stats=stats,
        session=session, flash_msg=msg, flash_type=mtype
    ))
    resp.delete_cookie("flash_msg"); resp.delete_cookie("flash_type")
    return resp


# ── Students ──────────────────────────────────────────────────────────────────

@app.route("/admin/students")
@admin_required
def admin_students(session):
    search    = request.args.get("q", "")
    students  = AC.list_students(search)
    msg, mt   = get_flash()
    resp = make_response(render_template(
        "admin/students.html", students=students,
        search=search, session=session, flash_msg=msg, flash_type=mt
    ))
    resp.delete_cookie("flash_msg"); resp.delete_cookie("flash_type")
    return resp


@app.route("/admin/students/add", methods=["GET", "POST"])
@admin_required
def admin_add_student(session):
    error = ""
    if request.method == "POST":
        ok, msg = AC.create_student(request.form)
        if ok:
            return flash_redirect(None, url_for("admin_students"), msg)
        error = msg
    return render_template("admin/student_form.html",
                           action="Add", student=None,
                           session=session, error=error)


@app.route("/admin/students/edit/<int:sid>", methods=["GET", "POST"])
@admin_required
def admin_edit_student(sid, session):
    student = AC.get_student(sid)
    error = ""
    if not student:
        return redirect(url_for("admin_students"))
    if request.method == "POST":
        ok, msg = AC.edit_student(sid, request.form)
        if ok:
            return flash_redirect(None, url_for("admin_students"), msg)
        error = msg
    return render_template("admin/student_form.html",
                           action="Edit", student=student,
                           session=session, error=error)


@app.route("/admin/students/delete/<int:sid>", methods=["POST"])
@admin_required
def admin_delete_student(sid, session):
    AC.remove_student(sid)
    return flash_redirect(None, url_for("admin_students"), "Student deleted successfully.")


# ── Questions ────────────────────────────────────────────────────────────────

@app.route("/admin/questions")
@admin_required
def admin_questions(session):
    search    = request.args.get("q", "")
    questions = AC.list_questions(search)
    msg, mt   = get_flash()
    resp = make_response(render_template(
        "admin/questions.html", questions=questions,
        search=search, session=session, flash_msg=msg, flash_type=mt
    ))
    resp.delete_cookie("flash_msg"); resp.delete_cookie("flash_type")
    return resp


@app.route("/admin/questions/add", methods=["GET", "POST"])
@admin_required
def admin_add_question(session):
    error = ""
    if request.method == "POST":
        ok, msg = AC.create_question(request.form, session["id"])
        if ok:
            return flash_redirect(None, url_for("admin_questions"), msg)
        error = msg
    return render_template("admin/question_form.html",
                           action="Add", question=None,
                           session=session, error=error)


@app.route("/admin/questions/edit/<int:qid>", methods=["GET", "POST"])
@admin_required
def admin_edit_question(qid, session):
    question = AC.get_question(qid)
    error = ""
    if not question:
        return redirect(url_for("admin_questions"))
    if request.method == "POST":
        ok, msg = AC.edit_question(qid, request.form)
        if ok:
            return flash_redirect(None, url_for("admin_questions"), msg)
        error = msg
    return render_template("admin/question_form.html",
                           action="Edit", question=question,
                           session=session, error=error)


@app.route("/admin/questions/delete/<int:qid>", methods=["POST"])
@admin_required
def admin_delete_question(qid, session):
    AC.remove_question(qid)
    return flash_redirect(None, url_for("admin_questions"), "Question deleted.")


# ── Results ──────────────────────────────────────────────────────────────────

@app.route("/admin/results")
@admin_required
def admin_results(session):
    results = AC.list_results()
    msg, mt = get_flash()
    resp = make_response(render_template(
        "admin/results.html", results=results,
        session=session, flash_msg=msg, flash_type=mt
    ))
    resp.delete_cookie("flash_msg"); resp.delete_cookie("flash_type")
    return resp


@app.route("/admin/results/<int:sid>")
@admin_required
def admin_result_detail(sid, session):
    detail = AC.result_detail(sid)
    return render_template("admin/result_detail.html",
                           detail=detail, session_id=sid, session=session)


# ── Export ───────────────────────────────────────────────────────────────────

@app.route("/admin/results/export")
@admin_required
def admin_export_results(session):
    """Export results as CSV (no JS required, pure server-side)."""
    results = AC.list_results()
    lines   = ["Student Name,Roll Number,Total Marks,Obtained,Percentage,Grade,Status,Date"]
    for r in results:
        lines.append(
            '"{full_name}","{roll_number}",{total_marks},{obtained_marks},'
            '{percentage},"{grade}","{result_status}","{calculated_at}"'.format(**r)
        )
    csv_content = "\n".join(lines)
    resp = make_response(csv_content)
    resp.headers["Content-Type"]        = "text/csv"
    resp.headers["Content-Disposition"] = "attachment; filename=exam_results.csv"
    return resp


# ══════════════════════════════════════════════════════════════════════════════
# STUDENT ROUTES
# ══════════════════════════════════════════════════════════════════════════════

@app.route("/student/login", methods=["GET", "POST"])
def student_login_page():
    error = ""
    if request.method == "POST":
        ok, msg, token = SC.login(
            request.form.get("username", ""),
            request.form.get("password", "")
        )
        if ok:
            resp = make_response(redirect(url_for("student_dashboard")))
            resp.set_cookie(STUDENT_COOKIE, token, httponly=True, max_age=3600)
            return resp
        error = msg
    return render_template("student/login.html", error=error)


@app.route("/student/logout")
def student_logout():
    token = request.cookies.get(STUDENT_COOKIE)
    SC.logout(token)
    resp = make_response(redirect(url_for("index")))
    resp.delete_cookie(STUDENT_COOKIE)
    return resp


@app.route("/student/dashboard")
@student_required
def student_dashboard(session):
    from app.models.admin_model import get_student_result_summary
    history = get_student_result_summary(session["id"])
    msg, mt = get_flash()
    resp = make_response(render_template(
        "student/dashboard.html", history=history,
        session=session, flash_msg=msg, flash_type=mt
    ))
    resp.delete_cookie("flash_msg"); resp.delete_cookie("flash_type")
    return resp


# ── Exam Flow ────────────────────────────────────────────────────────────────

@app.route("/student/exam/start")
@student_required
def exam_start(session):
    session_id, questions, instr_url, error = SC.start_exam(session["id"])
    if error:
        return flash_redirect(None, url_for("student_dashboard"), error, "danger")
    # Store exam state in cookies (small – just IDs)
    q_ids = ",".join(str(q["question_id"]) for q in questions)
    resp = make_response(redirect(url_for("exam_question", q_index=0)))
    resp.set_cookie("exam_session_id",  str(session_id), max_age=7200)
    resp.set_cookie("exam_question_ids", q_ids,          max_age=7200)
    resp.set_cookie("instr_url",         instr_url or "", max_age=60)
    return resp


@app.route("/student/exam/question/<int:q_index>", methods=["GET", "POST"])
@student_required
def exam_question(q_index, session):
    session_id = request.cookies.get("exam_session_id")
    q_ids_str  = request.cookies.get("exam_question_ids", "")

    if not session_id or not q_ids_str:
        return redirect(url_for("exam_start"))

    q_ids = [int(x) for x in q_ids_str.split(",") if x]
    total = len(q_ids)

    if q_index >= total:
        return redirect(url_for("exam_submit"))

    question = student_model.get_question_by_id(q_ids[q_index])
    if not question:
        return redirect(url_for("exam_submit"))

    audio    = SC.get_question_with_audio(question, q_index + 1)
    feedback = request.cookies.get("feedback_url", "")

    if request.method == "POST":
        answer = request.form.get("answer", "").strip().upper()
        ok, msg, fb_url = SC.submit_answer(
            int(session_id), session["id"], q_ids[q_index], answer
        )
        if ok:
            next_idx = q_index + 1
            resp = make_response(redirect(
                url_for("exam_question", q_index=next_idx) if next_idx < total
                else url_for("exam_submit")
            ))
            resp.set_cookie("feedback_url", fb_url or "", max_age=10)
            resp.delete_cookie("flash_msg"); resp.delete_cookie("flash_type")
            return resp
        # Invalid answer – reload with error
        return render_template("student/exam_question.html",
                               question=question, q_index=q_index,
                               total=total, audio=audio,
                               session=session, error=msg,
                               feedback_url=feedback)

    resp = make_response(render_template(
        "student/exam_question.html",
        question=question, q_index=q_index,
        total=total, audio=audio,
        session=session, error="",
        feedback_url=feedback
    ))
    resp.delete_cookie("feedback_url")
    return resp


@app.route("/student/exam/submit", methods=["GET", "POST"])
@student_required
def exam_submit(session):
    session_id = request.cookies.get("exam_session_id")
    if not session_id:
        return redirect(url_for("student_dashboard"))

    if request.method == "POST":
        result, result_audio = SC.finish_exam(int(session_id), session["id"])
        resp = make_response(redirect(url_for("exam_result")))
        resp.set_cookie("result_audio", result_audio or "", max_age=30)
        resp.delete_cookie("exam_session_id")
        resp.delete_cookie("exam_question_ids")
        return resp

    return render_template("student/exam_submit.html", session=session)


@app.route("/student/exam/result")
@student_required
def exam_result(session):
    # Find the latest completed session for this student
    from app.models.student_model import get_result
    from app.models.admin_model import get_student_result_summary
    history = get_student_result_summary(session["id"])
    if not history:
        return redirect(url_for("student_dashboard"))
    latest = history[0]
    result, answers = SC.get_result_with_answers(latest["session_id"])
    result_audio    = request.cookies.get("result_audio", "")
    resp = make_response(render_template(
        "student/result.html", result=result, answers=answers,
        session=session, result_audio=result_audio
    ))
    resp.delete_cookie("result_audio")
    return resp


# ─── Static / Audio ──────────────────────────────────────────────────────────

@app.route("/static/audio/<path:filename>")
def serve_audio(filename):
    audio_dir = os.path.join(app.static_folder, "audio")
    return send_from_directory(audio_dir, filename)


# ─── Run ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)
