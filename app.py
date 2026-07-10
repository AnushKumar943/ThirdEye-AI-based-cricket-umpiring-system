# app.py

from flask import Flask, render_template, request, redirect, url_for, session, Response, make_response
import os
import socket
from datetime import datetime
from utils.pdf_report import create_pdf_report, create_scorecard_pdf
from werkzeug.utils import secure_filename

from utils.video_processor import process_video
from utils.database import (
    init_db, create_default_admin, create_user, verify_user,
    save_history, get_history, get_stats, get_report, delete_history,
    get_admin_stats, get_all_history, get_user_count, get_user_profile,
    update_user_profile
)
from utils.camera import generate_camera_frames

app = Flask(__name__)
app.secret_key = "thirdeye-secret-key-change-later"
app.config["TEMPLATES_AUTO_RELOAD"] = True

UPLOAD_FOLDER = "static/uploads"
OUTPUT_FOLDER = "static/outputs"
PROFILE_FOLDER = "static/profile_images"

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["OUTPUT_FOLDER"] = OUTPUT_FOLDER
app.config["PROFILE_FOLDER"] = PROFILE_FOLDER

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)
os.makedirs(PROFILE_FOLDER, exist_ok=True)

init_db()
create_default_admin()

@app.after_request
def add_no_cache_headers(response):
    if request.path.startswith("/static/") or request.path in {"/video_feed", "/live-scores", "/tournament", "/settings"}:
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    return response

def get_lan_ip():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            return sock.getsockname()[0]
    except OSError:
        return socket.gethostbyname(socket.gethostname())

def print_startup_links(host, port):
    local_url = f"http://127.0.0.1:{port}"
    mobile_url = f"http://{get_lan_ip()}:{port}"

    print("")
    print("ThirdEye is starting:")
    print(f"  PC link:     {local_url}")
    print(f"  Mobile link: {mobile_url}")
    print("  Open the mobile link in Chrome on a phone connected to the same Wi-Fi.")
    print("")

ALLOWED_EXTENSIONS = {"mp4", "avi", "mov", "mkv"}
ALLOWED_IMAGE_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}
CRICKET_VIDEO_KEYWORDS = {
    "cricket", "match", "ball", "bat", "bowling", "bowler", "batsman",
    "batter", "lbw", "boundary", "pitch", "wicket", "over", "innings"
}

RULE_DETAILS = {
    "batting-rules": {
        "name": "Batting Rules",
        "summary": "Core laws for legal batting, running, dismissals, and fair play.",
        "online_url": "https://www.lords.org/mcc/the-laws-of-cricket",
        "video_url": "https://www.youtube.com/results?search_query=cricket+batting+rules",
        "points": [
            "The batter must protect the wicket while staying aware of the popping crease.",
            "Runs are completed only when both batters make good their ground.",
            "A batter can be dismissed bowled, caught, run out, stumped, LBW, hit wicket, or obstructing the field.",
            "The bat or any part of the batter grounded behind the crease can complete a run.",
            "The striker can be out hit wicket if the wicket is broken by the striker's bat or body during the act of playing a delivery.",
            "Short runs are not counted if a batter fails to make good ground before turning for another run."
        ],
        "umpire": "Watch crease position, completed runs, catches, hit wicket, and obstruction."
    },
    "bowling-rules": {
        "name": "Bowling Rules",
        "summary": "Rules for legal deliveries, no-balls, wides, bouncers, and over management.",
        "online_url": "https://www.lords.org/mcc/the-laws-of-cricket",
        "video_url": "https://www.youtube.com/results?search_query=cricket+bowling+rules+explained",
        "points": [
            "The bowler must deliver with a legal arm action and avoid overstepping the front crease.",
            "A delivery can be called wide if it passes outside the batter's reachable hitting area.",
            "No-ball calls apply for overstepping, dangerous full tosses, or illegal field placements.",
            "Short-pitched bowling is monitored for safety and match format limits.",
            "A legal over normally contains six fair deliveries, excluding wides and no-balls.",
            "The umpire can warn and remove a bowler from bowling for repeated dangerous or unfair bowling."
        ],
        "umpire": "Track the front foot, arm action, height, line, and dangerous bowling."
    },
    "fielding-rules": {
        "name": "Fielding Rules",
        "summary": "Rules for catches, boundary saves, substitutes, and fair fielding conduct.",
        "online_url": "https://www.lords.org/mcc/the-laws-of-cricket",
        "video_url": "https://www.youtube.com/results?search_query=cricket+fielding+rules",
        "points": [
            "A catch is complete only when the fielder has full control of ball and body movement.",
            "Boundary contact while touching the ball usually awards four or six runs.",
            "Fielders must not deliberately distract, obstruct, or deceive the batter unfairly.",
            "Substitute fielders may field but normally cannot bat, bowl, or keep wicket without approval.",
            "Fielders must respect powerplay and close-catching restrictions in limited-over formats.",
            "A boundary is judged by the fielder's first contact with the ball and their contact with ground beyond the rope."
        ],
        "umpire": "Judge control, boundary contact, fair movement, and fielding restrictions."
    },
    "lbw-rules": {
        "name": "LBW Rules",
        "summary": "Decision logic for pitching, impact, shot offered, and wicket projection.",
        "online_url": "https://www.lords.org/mcc/the-laws-of-cricket/lbw",
        "video_url": "https://www.youtube.com/results?search_query=lbw+law+explained+cricket",
        "points": [
            "The ball must pitch in line between wicket and wicket or outside off stump.",
            "Impact must be in line unless the batter offered no genuine shot.",
            "The projected path must be hitting the stumps.",
            "Inside edge before pad impact usually prevents an LBW decision.",
            "If the ball pitches outside leg stump, LBW cannot be given out.",
            "The umpire considers whether the ball would have hit the wicket after pad impact."
        ],
        "umpire": "Check pitching, impact, wicket path, bat involvement, and shot offered."
    },
    "drs-rules": {
        "name": "DRS Rules",
        "summary": "Review system rules for timing, umpire's call, and retained reviews.",
        "online_url": "https://www.icc-cricket.com/about/cricket/rules-and-regulations/playing-conditions",
        "video_url": "https://www.youtube.com/results?search_query=cricket+DRS+rules+explained",
        "points": [
            "Teams must request a review within the allowed time window.",
            "Ball tracking can return umpire's call for marginal pitching, impact, or wicket zones.",
            "A retained review is possible when the original decision remains because of umpire's call.",
            "Ultra-edge and visual evidence help decide bat or pad contact.",
            "The TV umpire checks available technology in a structured order depending on the appeal.",
            "Reviews are lost only when the evidence clearly overturns the reviewing team's request."
        ],
        "umpire": "Manage review timing, signal clearly, and apply technology outcomes."
    },
    "powerplay-rules": {
        "name": "Powerplay Rules",
        "summary": "Fielding restrictions and tactical limits during match phases.",
        "online_url": "https://www.icc-cricket.com/about/cricket/rules-and-regulations/playing-conditions",
        "video_url": "https://www.youtube.com/results?search_query=cricket+powerplay+rules",
        "points": [
            "Powerplay overs limit how many fielders can stand outside the inner circle.",
            "Restrictions vary by format and innings phase.",
            "Illegal field placement can result in a no-ball.",
            "Captains use powerplay phases to balance attacking fields and run control.",
            "In many T20 formats, only two fielders are allowed outside the circle during the first six overs.",
            "Umpires should confirm field placements before the bowler starts the run-up."
        ],
        "umpire": "Count fielders inside and outside the circle before each delivery."
    }
}

TECHNIQUE_DETAILS = {
    "batting-techniques": {
        "name": "Batting Techniques",
        "image": "photo-1531415074968-036ba1b575da",
        "summary": "Build a stable base, still head, clean bat path, and controlled contact.",
        "video_url": "https://www.youtube.com/results?search_query=batting+techniques+cricket",
        "points": ["Balanced stance", "Early trigger movement", "High elbow", "Soft hands for defense", "Full face through the line"],
        "drills": ["Drop-ball timing drill", "Front-foot shadow drives", "Single stump alignment drill"]
    },
    "bowling-techniques": {
        "name": "Bowling Techniques",
        "image": "photo-1578662996442-48f60103fc96",
        "summary": "Use a repeatable run-up, stable gather, strong front side, and accurate release.",
        "video_url": "https://www.youtube.com/results?search_query=cricket+bowling+technique",
        "points": ["Rhythmical approach", "Side-on alignment", "Front-arm pull", "Consistent seam release", "Balanced follow-through"],
        "drills": ["Target mat bowling", "Run-up marker drill", "Release-point video review"]
    },
    "fast-bowling-techniques": {
        "name": "Fast Bowling Techniques",
        "image": "photo-1624526267942-ab0ff8a3e972",
        "summary": "Generate pace with momentum, hip-shoulder separation, and a braced front leg.",
        "video_url": "https://www.youtube.com/results?search_query=fast+bowling+technique+cricket",
        "points": ["Explosive gather", "Strong back-foot contact", "Braced front leg", "Wrist behind the ball", "Aggressive follow-through"],
        "drills": ["Medicine ball throws", "Bound-to-crease drill", "Yorker target practice"]
    },
    "spin-bowling-techniques": {
        "name": "Spin Bowling Techniques",
        "image": "photo-1540747913346-19e32dc3e97e",
        "summary": "Use revolutions, drift, dip, pace changes, and field pressure to create mistakes.",
        "video_url": "https://www.youtube.com/results?search_query=spin+bowling+technique+cricket",
        "points": ["Strong finger or wrist action", "Loop control", "Pace variation", "Release disguise", "Consistent landing zone"],
        "drills": ["Spot bowling", "Flight variation drill", "One-hand spin release drill"]
    },
    "fielding-techniques": {
        "name": "Fielding Techniques",
        "image": "photo-1593766788306-28561086694e",
        "summary": "Stay low, attack the ball, transfer quickly, and throw with a stable base.",
        "video_url": "https://www.youtube.com/results?search_query=cricket+fielding+techniques",
        "points": ["Ready position", "Soft hands", "Clean pickup", "Quick transfer", "Accurate throwing lane"],
        "drills": ["Short catch ladder", "One-motion pickup", "Boundary relay throws"]
    },
    "wicket-keeping-techniques": {
        "name": "Wicket Keeping Techniques",
        "image": "photo-1624958450860-0419cc1c15f7",
        "summary": "Use compact footwork, soft gloves, quiet head position, and fast stump work.",
        "video_url": "https://www.youtube.com/results?search_query=wicket+keeping+techniques+cricket",
        "points": ["Low stance", "Head over gloves", "Rise with bounce", "Soft receiving hands", "Fast glove-to-stump movement"],
        "drills": ["Standing-up takes", "Deflection catches", "Stumping reaction drill"]
    }
}

SHOT_DETAILS = {
    "cover-drive": {
        "name": "Cover Drive",
        "difficulty": "Medium",
        "image_url": "https://images.unsplash.com/photo-1531415074968-036ba1b575da?auto=format&fit=crop&w=900&q=80",
        "image_query": "cricket batsman cover drive",
        "video_url": "https://www.youtube.com/results?search_query=cover+drive+cricket+technique",
        "summary": "A classical front-foot stroke played through extra cover with balance, timing, and a full bat face.",
        "techniques": ["Move the front foot toward the pitch of the ball.", "Keep the head over the front knee.", "Present a straight bat face through contact.", "Finish high with controlled hands."],
        "drills": ["Cone gate drive drill", "Throwdown half-volley practice", "Mirror alignment practice"]
    },
    "straight-drive": {
        "name": "Straight Drive",
        "difficulty": "Medium",
        "image_url": "https://images.unsplash.com/photo-1540747913346-19e32dc3e97e?auto=format&fit=crop&w=900&q=80",
        "image_query": "cricket batsman straight drive",
        "video_url": "https://www.youtube.com/results?search_query=straight+drive+cricket+technique",
        "summary": "A full-face shot played back past the bowler, ideal for balls on a full length around off or middle stump.",
        "techniques": ["Step to the line of the ball.", "Keep the bat vertical.", "Contact under the eyes.", "Hold the pose after impact."],
        "drills": ["Single stump drive drill", "Bowling machine full-length feed", "High-elbow shadow batting"]
    },
    "pull-shot": {
        "name": "Pull Shot",
        "difficulty": "Hard",
        "image_url": "https://images.unsplash.com/photo-1624526267942-ab0ff8a3e972?auto=format&fit=crop&w=900&q=80",
        "image_query": "cricket batsman pull shot",
        "video_url": "https://www.youtube.com/results?search_query=pull+shot+cricket+technique",
        "summary": "A powerful horizontal-bat shot against short-pitched bowling, usually hit in front of square or through midwicket.",
        "techniques": ["Pick length early.", "Shift weight onto the back foot.", "Roll wrists to control height.", "Keep eyes level through contact."],
        "drills": ["Tennis-ball bounce drill", "Short-ball reaction drill", "Controlled roll-wrist practice"]
    },
    "hook-shot": {
        "name": "Hook Shot",
        "difficulty": "Hard",
        "image_url": "https://images.unsplash.com/photo-1593766788306-28561086694e?auto=format&fit=crop&w=900&q=80",
        "image_query": "cricket batsman hook shot",
        "video_url": "https://www.youtube.com/results?search_query=hook+shot+cricket+technique",
        "summary": "An attacking response to a bouncer, played behind square with strong control of head and wrists.",
        "techniques": ["Get inside the line if possible.", "Keep the eyes on the ball.", "Rotate the torso, then hands.", "Control the top edge with wrist position."],
        "drills": ["Soft-ball bouncer drill", "Helmet net practice", "Back-foot balance drill"]
    },
    "cut-shot": {
        "name": "Cut Shot",
        "difficulty": "Medium",
        "image_url": "https://images.unsplash.com/photo-1624958450860-0419cc1c15f7?auto=format&fit=crop&w=900&q=80",
        "image_query": "cricket batsman cut shot",
        "video_url": "https://www.youtube.com/results?search_query=cut+shot+cricket+technique",
        "summary": "A back-foot stroke played square on the off side when the bowler offers width.",
        "techniques": ["Move back and across.", "Create room outside off stump.", "Hit late under the eyes.", "Keep the bat face angled down for control."],
        "drills": ["Width-feed drill", "Late-contact practice", "Point-region target drill"]
    },
    "sweep-shot": {
        "name": "Sweep Shot",
        "difficulty": "Medium",
        "image_url": "https://images.unsplash.com/photo-1531415074968-036ba1b575da?auto=format&fit=crop&w=900&q=80",
        "image_query": "cricket batsman sweep shot",
        "video_url": "https://www.youtube.com/results?search_query=sweep+shot+cricket+technique",
        "summary": "A low cross-bat shot against spin, used to disrupt length and access square-leg areas.",
        "techniques": ["Get low with the front knee bent.", "Reach the pitch or line of the ball.", "Swing horizontally with control.", "Keep the head still."],
        "drills": ["Kneeling sweep drill", "Spin feed repetition", "Target mat sweep zones"]
    },
    "reverse-sweep": {
        "name": "Reverse Sweep",
        "difficulty": "Expert",
        "image_url": "https://images.unsplash.com/photo-1540747913346-19e32dc3e97e?auto=format&fit=crop&w=900&q=80",
        "image_query": "cricket batsman reverse sweep",
        "video_url": "https://www.youtube.com/results?search_query=reverse+sweep+cricket+technique",
        "summary": "A deceptive sweep variation that changes the scoring angle and pressures off-side fields.",
        "techniques": ["Commit early to the switch.", "Keep the head over the ball.", "Use soft wrists for placement.", "Choose the shot only against safe length and line."],
        "drills": ["Paddle placement drill", "Slow spin feeds", "Angle-control target practice"]
    },
    "lofted-shot": {
        "name": "Lofted Shot",
        "difficulty": "Hard",
        "image_url": "https://images.unsplash.com/photo-1624526267942-ab0ff8a3e972?auto=format&fit=crop&w=900&q=80",
        "image_query": "cricket batsman lofted shot",
        "video_url": "https://www.youtube.com/results?search_query=lofted+shot+cricket+technique",
        "summary": "An aerial attacking stroke designed to clear the infield or boundary with controlled power.",
        "techniques": ["Build a strong base.", "Swing through the intended line.", "Keep shape instead of over-hitting.", "Target safe scoring zones."],
        "drills": ["Range-hitting sets", "Power base drill", "Boundary target practice"]
    }
}

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

def allowed_image(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_IMAGE_EXTENSIONS

def looks_like_cricket_video(filename):
    name = os.path.splitext(filename or "")[0].lower()
    return any(keyword in name for keyword in CRICKET_VIDEO_KEYWORDS)

def save_uploaded_video(video):
    filename = secure_filename(video.filename)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    unique_filename = f"{timestamp}_{filename}"
    input_path = os.path.join(app.config["UPLOAD_FOLDER"], unique_filename)
    video.save(input_path)
    return input_path

def is_logged_in():
    return "user_id" in session

def is_admin():
    return session.get("role") == "admin"

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        ok, message = create_user(
            request.form.get("name"),
            request.form.get("email"),
            request.form.get("password")
        )
        if ok:
            return redirect(url_for("login"))
        return render_template("register.html", error=message)
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        user = verify_user(request.form.get("email"), request.form.get("password"))
        if user:
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            session["user_email"] = user["email"]
            session["role"] = user.get("role", "user")

            if session["role"] == "admin":
                return redirect(url_for("admin"))

            return redirect(url_for("dashboard"))

        return render_template("login.html", error="Invalid email or password.")

    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))

@app.route("/dashboard")
def dashboard():
    if not is_logged_in():
        return redirect(url_for("login"))

    stats = get_stats(session["user_id"])
    return render_template("dashboard.html", stats=stats, active_users=get_user_count())

@app.route("/profile", methods=["GET", "POST"])
def profile():
    if not is_logged_in():
        return redirect(url_for("login"))

    profile_data = get_user_profile(session["user_id"])

    if request.method == "POST":
        image_path = profile_data.get("profile_image") if profile_data else None
        image = request.files.get("profile_image")

        if image and image.filename:
            if not allowed_image(image.filename):
                stats = get_stats(session["user_id"])
                return render_template("profile.html", stats=stats, profile=profile_data, error="Upload JPG, PNG, JPEG, or WEBP profile images only.")

            filename = secure_filename(f"user_{session['user_id']}_{image.filename}")
            image.save(os.path.join(app.config["PROFILE_FOLDER"], filename))
            image_path = f"profile_images/{filename}"

        first_name = request.form.get("first_name", "").strip()
        last_name = request.form.get("last_name", "").strip()
        full_name = " ".join(part for part in [first_name, last_name] if part).strip()

        update_user_profile(session["user_id"], {
            "first_name": first_name,
            "last_name": last_name,
            "age": request.form.get("age"),
            "address": request.form.get("address", "").strip(),
            "pincode": request.form.get("pincode", "").strip(),
            "gender": request.form.get("gender", "").strip(),
            "profile_image": image_path
        })

        if full_name:
            session["user_name"] = full_name

        return redirect(url_for("profile"))

    stats = get_stats(session["user_id"])
    profile_data = get_user_profile(session["user_id"])
    full_name = " ".join(part for part in [profile_data.get("first_name"), profile_data.get("last_name")] if part).strip() if profile_data else ""
    if full_name:
        session["user_name"] = full_name
    return render_template("profile.html", stats=stats, profile=profile_data)

@app.route("/history")
def history():
    if not is_logged_in():
        return redirect(url_for("login"))

    rows = get_history(session["user_id"])
    return render_template("history.html", rows=rows)

@app.route("/delete-history/<int:history_id>")
def delete_history_route(history_id):
    if not is_logged_in():
        return redirect(url_for("login"))

    delete_history(history_id, session["user_id"])
    return redirect(url_for("history"))

@app.route("/report/<int:history_id>")
def report(history_id):
    if not is_logged_in():
        return redirect(url_for("login"))

    row = get_report(history_id, None if is_admin() else session["user_id"])

    if not row:
        return redirect(url_for("history"))

    return render_template("report.html", row=row)

@app.route("/download-report/<int:history_id>")
def download_report(history_id):
    if not is_logged_in():
        return redirect(url_for("login"))

    row = get_report(history_id, None if is_admin() else session["user_id"])

    if not row:
        return redirect(url_for("history"))

    report_text = row.get("report_text") or "ThirdEye report not available."

    response = make_response(report_text)
    response.headers["Content-Type"] = "text/plain"
    response.headers["Content-Disposition"] = f"attachment; filename=ThirdEye_Report_{history_id}.txt"

    return response

@app.route("/admin")
def admin():
    if not is_logged_in() or not is_admin():
        return redirect(url_for("login"))

    stats = get_admin_stats()
    rows = get_all_history()

    return render_template("admin.html", stats=stats, rows=rows)

@app.route("/live")
def live():
    if not is_logged_in():
        return redirect(url_for("login"))

    return render_template("live.html")

@app.route("/rules")
def rules():
    if not is_logged_in():
        return redirect(url_for("login"))

    return render_template("rules.html", rules=RULE_DETAILS)

@app.route("/rules/<slug>")
def rule_detail(slug):
    if not is_logged_in():
        return redirect(url_for("login"))

    rule = RULE_DETAILS.get(slug)
    if not rule:
        return redirect(url_for("rules"))

    return render_template("feature_detail.html", feature=rule, category="Cricket Rules", back_url=url_for("rules"))

@app.route("/techniques")
def techniques():
    if not is_logged_in():
        return redirect(url_for("login"))

    return render_template("techniques.html", techniques=TECHNIQUE_DETAILS)

@app.route("/techniques/<slug>")
def technique_detail(slug):
    if not is_logged_in():
        return redirect(url_for("login"))

    technique = TECHNIQUE_DETAILS.get(slug)
    if not technique:
        return redirect(url_for("techniques"))

    return render_template("feature_detail.html", feature=technique, category="Cricket Techniques", back_url=url_for("techniques"))

@app.route("/shots")
def shots():
    if not is_logged_in():
        return redirect(url_for("login"))

    return render_template("shots.html", shots=SHOT_DETAILS)

@app.route("/shots/<slug>")
def shot_detail(slug):
    if not is_logged_in():
        return redirect(url_for("login"))

    shot = SHOT_DETAILS.get(slug)
    if not shot:
        return redirect(url_for("shots"))

    return render_template("shot_detail.html", shot=shot, back_url=url_for("shots"))

@app.route("/stores")
def stores():
    if not is_logged_in():
        return redirect(url_for("login"))

    profile_data = get_user_profile(session["user_id"])
    return render_template("stores.html", profile=profile_data)

@app.route("/coaching")
def coaching():
    if not is_logged_in():
        return redirect(url_for("login"))

    profile_data = get_user_profile(session["user_id"])
    return render_template("coaching.html", profile=profile_data)

@app.route("/live-scores")
def live_scores():
    if not is_logged_in():
        return redirect(url_for("login"))

    show_scorecard = "new" in request.args or "match" in request.args
    return render_template("live_scores.html", show_scorecard=show_scorecard)

@app.route("/tournament")
def tournament():
    if not is_logged_in():
        return redirect(url_for("login"))

    return render_template("tournament.html")

@app.route("/player-statistics")
def player_statistics():
    if not is_logged_in():
        return redirect(url_for("login"))

    stats = get_stats(session["user_id"])
    return render_template("player_statistics.html", stats=stats)

@app.route("/settings")
def settings():
    if not is_logged_in():
        return redirect(url_for("login"))

    database_url = os.environ.get("DATABASE_URL", "sqlite:///thirdeye.db")
    return render_template("settings.html", database_url=database_url)

@app.route("/video_feed")
def video_feed():
    response = Response(generate_camera_frames(), mimetype="multipart/x-mixed-replace; boundary=frame")
    response.headers["X-Accel-Buffering"] = "no"
    return response

@app.route("/scorecard-pdf", methods=["POST"])
def scorecard_pdf():
    if not is_logged_in():
        return redirect(url_for("login"))

    scorecard = request.get_json(silent=True) or {}
    pdf_path = create_scorecard_pdf(scorecard)

    response = make_response(open(pdf_path, "rb").read())
    response.headers["Content-Type"] = "application/pdf"
    response.headers["Content-Disposition"] = f"attachment; filename={os.path.basename(pdf_path)}"

    return response

@app.route("/lbw", methods=["GET", "POST"])
def lbw():
    if not is_logged_in():
        return redirect(url_for("login"))

    if request.method == "POST":
        video = request.files.get("video")

        if not video or video.filename == "":
            return render_template("lbw.html", error="Please upload a cricket video.")

        if not allowed_file(video.filename):
            return render_template("lbw.html", error="Only MP4, AVI, MOV, MKV videos are allowed.")

        input_path = save_uploaded_video(video)

        result = process_video(input_path, mode="lbw")
        history_id = save_history(session["user_id"], "LBW", result)
        result["history_id"] = history_id

        return render_template("result.html", title="LBW Analysis Result", result=result)

    return render_template("lbw.html")

@app.route("/boundary", methods=["GET", "POST"])
def boundary():
    if not is_logged_in():
        return redirect(url_for("login"))

    if request.method == "POST":
        video = request.files.get("video")
        ground_size = request.form.get("ground_size", "70")

        if not video or video.filename == "":
            return render_template("boundary.html", error="Please upload a cricket video.")

        if not allowed_file(video.filename):
            return render_template("boundary.html", error="Only MP4, AVI, MOV, MKV videos are allowed.")

        try:
            ground_size = float(ground_size)
        except (TypeError, ValueError):
            return render_template("boundary.html", error="Enter a valid ground size in meters.")

        input_path = save_uploaded_video(video)

        result = process_video(input_path, mode="boundary", ground_size=ground_size)
        history_id = save_history(session["user_id"], "BOUNDARY", result)
        result["history_id"] = history_id

        return render_template("result.html", title="Boundary Prediction Result", result=result)

    return render_template("boundary.html")

@app.route("/heatmap", methods=["GET", "POST"])
def heatmap():
    if not is_logged_in():
        return redirect(url_for("login"))

    if request.method == "POST":
        video = request.files.get("video")

        if not video or video.filename == "":
            return render_template("heatmap.html", error="Please upload one over video.")

        if not allowed_file(video.filename):
            return render_template("heatmap.html", error="Only MP4, AVI, MOV, MKV videos are allowed.")

        input_path = save_uploaded_video(video)

        result = process_video(input_path, mode="heatmap")
        history_id = save_history(session["user_id"], "HEATMAP", result)
        result["history_id"] = history_id

        return render_template("result.html", title="Pitch Heatmap Result", result=result)

    return render_template("heatmap.html")

@app.route("/download-pdf-report/<int:history_id>")
def download_pdf_report(history_id):
    if not is_logged_in():
        return redirect(url_for("login"))

    row = get_report(history_id, None if is_admin() else session["user_id"])

    if not row:
        return redirect(url_for("history"))

    pdf_path = create_pdf_report(row)

    response = make_response(open(pdf_path, "rb").read())
    response.headers["Content-Type"] = "application/pdf"
    response.headers["Content-Disposition"] = f"attachment; filename=ThirdEye_Report_{history_id}.pdf"

    return response

if __name__ == "__main__":
    debug_enabled = os.environ.get("THIRDEYE_DEBUG", "").lower() in {"1", "true", "yes"}
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", 5001))

    print_startup_links(host, port)

    app.run(
        host=host,
        port=port,
        debug=debug_enabled,
        use_reloader=debug_enabled,
        threaded=True
    )
