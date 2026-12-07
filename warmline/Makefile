dev:
	python scripts/seed.py
	uvicorn app.main:app --reload --port 8000

seed:
	python scripts/seed.py

emails:
	python scripts/find_emails.py --limit 20

test:
	python -m pytest -q

css:  # rebuild app/static/app.css after changing template classes (needs Node)
	cd frontend && npx tailwindcss@3.4.17 -c tailwind.config.js -i input.css -o ../app/static/app.css --minify
