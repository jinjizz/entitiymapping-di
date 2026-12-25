# Security

What protects what, and where it is in the code. To report a weakness, open a private advisory on GitHub (Security → Report
a vulnerability), not an issue.

## Who gets in

| Way in | For | Checked by |
|---|---|---|
| OpenID Connect: Microsoft, Google, any other | people | signature, issuer, audience, nonce, PKCE (`identity/oidc.py`) |
| SAML 2.0 | people | signed answers only, to a request we made, once (`identity/saml.py`, on python3-saml) |
| Setup link | the first administrator, or when everyone is locked out | made on the server, works once, 30 minutes |
| Access key | AI tools (`/platform/mcp`) and the directory (`/scim/v2`) | stored as a hash; one purpose; always ends |
| Service token | the services among themselves | compared in constant time (`propdocs_core/service_auth.py`) |

**Sessions** are rows in Postgres; the cookie holds only a random value (`__Host-`, `Secure`, `HttpOnly`, `SameSite=Lax`).
They end after 10 hours, after 2 hours idle, on signing out, and at once when someone is deactivated or gets another role. Both
times are in *Matching → Settings*. *Settings → People* signs a person out everywhere.

**Second factor** (*Settings → Configuration → Security*, or `PDR_SECOND_FACTOR`): nobody, administrators, or
everyone. If the directory says it checked one, PropDocs does not ask again; otherwise it asks for a code from an
authenticator app, with ten recovery codes. The first set-up happens at sign-in, so whoever holds a stolen password *before*
that could set up their own app: check it in your directory if you can.

**Roles** are checked on the server for every route ([table](ARCHITECTURE.md#security)). The directory decides who may enter;
what they may do is decided in PropDocs, so a wrong group in the directory cannot make an administrator.

## What the database enforces by itself

Three rules hold even when our code is wrong (`propdocs_core/security.py`, on Postgres):

1. **Requests from the website run as `propdocs_public`.** Row-level security shows it listed buildings and published public
   documents, a few columns of them, and lets it add an enquiry. Nothing else exists for it.
2. **History is append-only.** A trigger refuses to change or delete a line of the audit log, for the owner too.
3. **Services do not own the tables.** With `deploy/postgres/roles.sql` they sign in as a role that reads and writes rows,
   but cannot change the schema, the policies or the history. The owner's login is used by the schema job and the backup.

*System health* says whether the first rule is active.

## What travels and what is stored

- **HTTPS** ends at the edge or ingress. HSTS is sent only when the visitor came by HTTPS. Inside the cluster, traffic is
  plain and limited by network policies; if yours must be encrypted too, use a service mesh.
- **To the database, storage, search and cache**, use `sslmode=verify-full`, `PDR_S3_SECURE=true`, `https://` and `rediss://`.
- **Stored passwords and tokens** are encrypted with `PDR_SECRET_KEY`, never sent to the browser and never logged. A new address
  needs its password again. [Changing the key](OPERATIONS.md#change-the-encryption-key).
- **Documents** are not encrypted by PropDocs: switch on encryption in your object store.
- **Personal data** is in enquiries, people, sessions and the history. Closed enquiries are deleted after
  `PDR_KEEP_CLOSED_ENQUIRIES_DAYS`; set it to what your privacy notice promises (0 keeps them).

## What the containers may do

No root, no Linux capabilities, a read-only disk, no Kubernetes token. The website can reach the backend and nothing else.
Scripts run only from our own origin (content security policy). Remote MCP servers go through the
[egress guard](MCP_GUIDE.md); only `connectors` can open repository credentials.

## What is checked, and when

| Check | When |
|---|---|
| Tests of roles, sessions, sign-in, row-level security, read-only MCP; the chart against Kubernetes' own definitions | every push to `main` |
| Known weaknesses in packages and images | by hand, monthly and before a release: [the commands](OPERATIONS.md#keep-it-up-to-date) |

On December 25, 2026 none of the seven images had a serious weakness with a fix available.

## Known trade-offs

- One service token for all services. Whoever has it can act as any of them; network policies are the second barrier.
- Sign-in with a directory needs `PDR_ADMIN_PUBLIC_URL` to be right, or the directory refuses the return address.
- An administrator can point PropDocs at any address inside the network: that is the job of the Configuration page.
