# Tee times

[![Test](https://github.com/cs390f26/tee-time-phase2/actions/workflows/test.yml/badge.svg)](https://github.com/cs390f26/tee-time-phase2/actions/workflows/test.yml)
[![CloudFormation](https://github.com/cs390f26/tee-time-phase2/actions/workflows/cloudformation.yml/badge.svg)](https://github.com/cs390f26/tee-time-phase2/actions/workflows/cloudformation.yml)
[![Workflows](https://github.com/cs390f26/tee-time-phase2/actions/workflows/workflows.yml/badge.svg)](https://github.com/cs390f26/tee-time-phase2/actions/workflows/workflows.yml)

In this implementation of the tee-time application, the `.html`, `.css`, and `.js` files are served separately from the Flask API. On your laptop the Flask server and MySQL run on the same machine. On AWS the database is Amazon RDS (MySQL).

When run locally, one web server provides the static content (`.html`, `.css`, and `.js` files) on port 8080, and a second web server runs on port 5000 to serve the API.

On AWS the static content is provided by an S3 website. An Application Load Balancer in a public subnet receives each API request and sends it to a Flask instance in an Auto Scaling group (one to three instances) in private subnets. Every Flask instance uses MySQL on Amazon RDS, also in the private subnets. The database password is in Secrets Manager, and the instances read it with the Learner Lab instance profile. SSH reaches a Flask instance only through a jump box in a public subnet.

When the JavaScript calls the API, that call is a cross-origin request. Browsers block it unless the API explicitly allows it. This project uses [`flask-cors`](https://flask-cors.readthedocs.io/en/latest/) to send those headers.

The API sends `Access-Control-Allow-Origin: *`. That header tells the browser that any website may read the API's responses. It fits this service, which has no login and sets no cookies. It is a poor policy for a system that keeps a session: that system names the one site allowed to call it, and it does not use `*`.

`ui/config.js` sets `DEPLOY_URL`. The pages call that address, except when they are served from `127.0.0.1` or `localhost`, where they call `http://127.0.0.1:5000`. `.env` is the API's configuration for MySQL. The pages do not read it.


## Documentation

| Doc | Contents |
|-----|----------|
| [Development setup](docs/development.md) | Virtualenv, install, unit tests, lint, `.env`, MySQL, run the API and the pages |
| [Deploy the pages](docs/deploy-s3.md) | Create the website bucket, set `DEPLOY_URL`, and upload `ui/` |
| [Deploy with CloudFormation](docs/deploy-cloudformation.md) | CLI: one stack for the VPC, jump box, RDS, the load balancer, and the Auto Scaling group |
| [Deploy with GitHub Actions](docs/deploy-github-actions.md) | Run that stack and publish `ui/` from the Actions tab |
| [Design](docs/design.md) | Pages, modules, tables, data types |
| [Use cases](docs/use-cases.md) | Browse, book, members, and health |
| [Git workflow](docs/git-workflow.md) | How the group uses git |


## Quick start

- Create a virtual environment and install dependencies
- Configure `.env` with the MySQL settings
- Start MySQL and load the schema
- Run `python -m tee_time.app` and `python -m http.server 8080 --directory ui`
- Open [http://127.0.0.1:8080/](http://127.0.0.1:8080/)


See [Development setup](docs/development.md) for full steps.