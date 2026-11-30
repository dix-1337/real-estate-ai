# Real Estate AI

Real Estate AI is a local-first real estate agency application. The planned MVP
includes a public property catalog, client accounts, request management, and an
AI assistant that answers using the catalog and verified knowledge sources.

## Development status

The repository is at the bootstrap stage. Application services, a runnable
Compose setup, demo accounts, and application tests will be added in later tasks.
The current tree contains the project specifications and repository configuration.

- [Product specification](PROJECT.md) describes requirements and business rules.
- [Architecture](ARCHITECTURE.md) records technical decisions and system boundaries.
- [Roadmap](ROADMAP.md) tracks tasks, dependencies, and acceptance criteria.
- [Contributor instructions](AGENTS.md) define the development and review workflow.
- [Changelog](CHANGELOG.md) records significant changes.

## Contribution and local configuration

The private GitHub repository uses GitHub Flow. After the initial bootstrap on
`main`, use one short-lived branch per roadmap task and write Conventional
Commits. The project owner authorizes pushes and pull requests and accepts
changes before merging. Required CI checks apply once CI is introduced.

Keep local environment values in an ignored `.env` file. Use
[.env.example](.env.example) for settings documentation and safe placeholders.
Review staged filenames and content before committing. Keep real credentials,
personal data, private dumps, and local generated output out of Git.
