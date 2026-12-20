import uvicorn

from menhir.api.app import LOCAL_HOST, create_app
from menhir.core.app_directories import AppDirectories

DEVELOPMENT_PORT = 8765


def main() -> None:
    uvicorn.run(create_app(AppDirectories()), host=LOCAL_HOST, port=DEVELOPMENT_PORT)


if __name__ == "__main__":
    main()
