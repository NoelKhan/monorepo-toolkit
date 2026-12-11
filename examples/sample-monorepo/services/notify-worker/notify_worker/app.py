"""Admin hooks for the worker."""

from flask import Flask

app = Flask(__name__)


@app.route("/jobs", methods=["GET", "POST"])
def jobs():
    """List or enqueue jobs."""
    return {"jobs": []}


@app.route("/jobs/<int:job_id>", methods=["DELETE"])
def cancel(job_id):
    """Cancel one job."""
    return {"cancelled": job_id}
