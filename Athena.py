import logging
import os

from dotenv import load_dotenv

load_dotenv()

from athena_app import create_app  # noqa: E402

app = create_app()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    app.run(
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "5000")),
        debug=os.getenv("FLASK_DEBUG", "0").lower() in ("1", "true", "yes"),
    )
