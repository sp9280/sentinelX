# Module Boundaries

Each module in `backend/app/modules/<name>/` owns its models, schemas, repository, service, router, and tests.

## Rules

- **Routers are thin**: HTTP validation, dependency injection, and delegating to services.
- **Repositories own SQL**: No raw SQLAlchemy queries in routers or other modules' services.
- **Services own business logic & transactions**: Multi-step state changes and audit writes happen in the same service transaction.
- **Cross-module communication**: Modules communicate via service interfaces or outbox/domain events—never by importing another module's private repository.
- **Tenant isolation**: Every organization-scoped repository method requires `organization_id` resolved from the authenticated membership/source credential, never from untrusted client parameters.
