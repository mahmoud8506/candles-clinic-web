# Candles Clinics - web program (trial build)

A complete web version of the Candles Clinics clinic program: appointments, patient
files, session recording and invoices, services and prices, reports with print and
CSV, inventory, staff accounts and permissions, offers and banners, and a patient
portal. Arabic right-to-left staff pages, Latin digits, the clinic's own wording.

It is one Python program with its own SQLite database. Python standard library only:
no packages to install.

## Run it locally

```
python server.py
```

Then open http://127.0.0.1:8771 - the first page asks you to create the admin
account, and the program builds its database next to the sources in `data/`.

## Run it in a container

```
docker build -t candles-clinic .
docker run -p 8771:8771 candles-clinic
```

The program reads `HOST` and `PORT` from the environment, so a host can set both.

## Trial deployment

- `fly.toml` - always on, no sleep (`auto_stop_machines = false`).
- `render.yaml` - the Render equivalent; the free plan sleeps when idle.

On a host, the database lives inside the container: it is created fresh on the first
visit, and it resets whenever the container is replaced. That is what a trial wants -
no real clinic data ever leaves the clinic.

## Please note

This is a demo build for trying the program, not a production service. Anyone with the
link can create the admin account and use it. Do not enter real patient data.
