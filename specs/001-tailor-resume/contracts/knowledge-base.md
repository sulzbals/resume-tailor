# Contract: Career Knowledge Base

The knowledge base (KB) is a directory outside this repository. The application only reads it. Field types and rules are defined in the [domain model](../../../docs/domain-model.md).

## Layout

```text
career-knowledge-base/
├── kb.yaml               # required: schema_version
├── contact.yaml          # required
├── experiences/          # required: at least one file
│   ├── 01-acme.yaml      # one job per file
│   └── 02-globex.yaml
├── education.yaml        # optional: list
└── publications.yaml     # optional: list
```

- `.yaml` and `.yml` files in `experiences/` are read in filename order, which is the "KB order" used to break ties.
- Achievements are nested under their job, most significant first. `experience_id` is filled in by the loader and must not be written.
- An education record and an achievement cannot share an ID.
- Unknown and repeated fields are errors. Other files in the directory are ignored.

## Examples

```yaml
# kb.yaml
schema_version: "1"
```

```yaml
# contact.yaml
full_name: Alex Example
email: alex@example.com
location: Lisbon, Portugal
phone: "+351 000 000 000"
```

```yaml
# experiences/01-acme.yaml
id: exp-acme
employer: Acme Logistics
start_date: "2021-03"
end_date: null            # current job
location: Remote
official_title: Software Engineer
allowed_titles: [Software Engineer, Backend Engineer]
achievements:
  - id: ach-acme-orders
    context: Order service for 40 warehouses
    action: Rebuilt the order API as an asynchronous service
    result: Cut p95 latency from 900 ms to 200 ms
    technologies: [Python, FastAPI, PostgreSQL]
    competencies: [API design]
```

```yaml
# education.yaml
- id: edu-example-bsc
  institution: Example University
  degree: BSc
  field: Computer Science
  end_date: "2018-07"
```

```yaml
# publications.yaml
- id: pub-queues
  title: A Study of Queues
  year: 2020
  authors: [Alex Example, Sam Sample]
```

## Snapshot ID

SHA-256 over the relative path, length and bytes of every file read, in path order. If the directory is in a git repository, the commit is recorded as well.
