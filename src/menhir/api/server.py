import uvicorn

from menhir.api.app import LOCAL_HOST, create_app

DEVELOPMENT_PORT = 8765


def main() -> None:
    uvicorn.run(create_app(), host=LOCAL_HOST, port=DEVELOPMENT_PORT)


if __name__ == "__main__":
    main()
