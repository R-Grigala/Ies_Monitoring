from flask import Blueprint, redirect, render_template, request, url_for

from app.config import Config

seismic_stations_blueprint = Blueprint(
    "seismic_stations",
    __name__,
    template_folder=Config.TEMPLATES_FOLDERS + "/seismic_stations",
)
SUPPORTED_LANGS = {"en", "ka"}


def _preferred_lang():
    cookie_lang = request.cookies.get("lang")
    if cookie_lang in SUPPORTED_LANGS:
        return cookie_lang
    return "en"


@seismic_stations_blueprint.route("/published_stations")
@seismic_stations_blueprint.route("/<lang>/published_stations")
def published_stations(lang=None):
    if lang is None:
        return redirect(url_for("seismic_stations.published_stations", lang=_preferred_lang()))
    if lang not in SUPPORTED_LANGS:
        return redirect(url_for("seismic_stations.published_stations", lang="en"))
    return render_template("publishedStations.html")
