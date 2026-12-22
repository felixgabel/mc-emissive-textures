import json
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen


pack = Path("src") / os.environ["PACK_NAME"]
readme = pack / "README.md"
body = readme.read_text(encoding="utf-8")
if not body.strip():
    raise SystemExit(f"Description is empty: {readme}")

project = quote(os.environ["MODRINTH_PROJECT"], safe="")
project_url = f"https://api.modrinth.com/v2/project/{project}"


def update_project(url: str, data: bytes, content_type: str, label: str) -> None:
    request = Request(
        url,
        data=data,
        headers={
            "Authorization": os.environ["MODRINTH_TOKEN"],
            "Content-Type": content_type,
            "User-Agent": "felixgabel/mc-emissive-textures (GitHub Actions)",
        },
        method="PATCH",
    )
    try:
        with urlopen(request, timeout=30) as response:
            if response.status != 204:
                raise SystemExit(
                    f"Unexpected response updating {label}: HTTP {response.status}"
                )
    except HTTPError as error:
        raise SystemExit(
            f"Failed to update {label}: HTTP {error.code} {error.reason}"
        ) from error
    except URLError as error:
        raise SystemExit(f"Failed to update {label}: {error.reason}") from error

    print(f"Updated Modrinth {label}")


update_project(
    project_url,
    json.dumps({"body": body, "description": os.environ["MODRINTH_SUMMARY"]}).encode("utf-8"),
    "application/json",
    f"description and summary for {pack.name}",
)

icon_type = os.environ["MODRINTH_ICON"]
if icon_type:
    icon = pack / f"modrinth.{icon_type}"
    update_project(
        project_url + f"/icon?ext={icon_type}",
        icon.read_bytes(),
        f"image/{icon_type}",
        f"icon from {icon}",
    )
else:
    print(f"No Modrinth icon in {pack}; keeping the existing icon.")
