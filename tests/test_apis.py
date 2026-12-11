from monorepo_toolkit.apis import catalog, scan_project
from monorepo_toolkit.config import DEFAULTS
from monorepo_toolkit.discover import Project, discover

FASTAPI = '''
from fastapi import FastAPI, APIRouter

app = FastAPI()
r = APIRouter(prefix="/v1")


@app.get("/health")
def health():
    """Liveness probe.

    More text.
    """


@r.post("/items")
async def make():
    pass


@app.api_route("/both", methods=["GET", "PUT"])
def both():
    pass


@app.websocket("/ws")
async def ws(sock):
    pass


@app.get(path="/kw")
def kw():
    pass


@other_decorator
def plain():
    pass
'''

FLASK = """
from flask import Flask, Blueprint

app = Flask(__name__)
bp = Blueprint("admin", __name__, url_prefix="/admin")


@app.route("/")
def index():
    pass


@bp.route("/users", methods=["POST", "delete"])
def users():
    pass
"""


def routes(root, name="svc", include_readme=True):
    eps = scan_project(Project(name, root / name), root, include_readme)
    return [(e.kind, e.method, e.path) for e in eps]


def test_fastapi(tree):
    root = tree({"svc/main.py": FASTAPI})
    assert routes(root) == [
        ("fastapi", "GET", "/health"),
        ("fastapi", "POST", "/v1/items"),
        ("fastapi", "GET", "/both"),
        ("fastapi", "PUT", "/both"),
        ("fastapi", "WS", "/ws"),
        ("fastapi", "GET", "/kw"),
    ]
    ep = scan_project(Project("svc", root / "svc"), root)[0]
    assert ep.summary == "Liveness probe." and ep.file == "svc/main.py" and ep.line == 8


def test_flask_with_blueprint_prefix(tree):
    root = tree({"svc/app.py": FLASK})
    assert routes(root) == [
        ("flask", "GET", "/"),
        ("flask", "DELETE", "/admin/users"),
        ("flask", "POST", "/admin/users"),
    ]


def test_express_ignores_tests_and_dts(tree):
    js = "router.get('/a', h)\napp.post(\"/b\", h)\nuserRouter.delete(`/c`, h)\nfoo.get('/no')\n"
    root = tree({"svc/server.js": js, "svc/x.test.js": "app.get('/t')", "svc/tests/y.js": "app.get('/t')"})
    assert routes(root) == [("express", "GET", "/a"), ("express", "POST", "/b"), ("express", "DELETE", "/c")]


def test_openapi_json_and_yaml(tree):
    doc = {"paths": {"/b": {"get": {"summary": "B"}, "parameters": []}, "/a": {"post": {}}}}
    yml = "openapi: 3.0.0\npaths:\n  /y:\n    get:\n      summary: y\n  '/z/{id}':\n    delete: {}\ncomponents: {}\n"
    root = tree({"svc/openapi.json": doc, "svc/openapi.yaml": yml})
    assert sorted(routes(root)) == [
        ("openapi", "DELETE", "/z/{id}"),
        ("openapi", "GET", "/b"),
        ("openapi", "GET", "/y"),
        ("openapi", "POST", "/a"),
    ]


def test_graphql_operations(tree):
    gql = "# comment type Query { nope: Int }\ntype Query {\n  a: Int\n  b(id: ID): Int\n}\nextend type Mutation {\n  c: Int\n}\n"
    root = tree({"svc/schema.graphql": gql})
    assert routes(root) == [("graphql", "QUERY", "a"), ("graphql", "QUERY", "b"), ("graphql", "MUTATION", "c")]


def test_readme_only_when_no_code_routes(tree):
    readme = "# x\n\n- GET /users\n- `POST /users/{id}`.\nGETTING started\n"
    root = tree({"a/README.md": readme, "b/README.md": readme, "b/main.py": FASTAPI})
    assert routes(root, "a") == [("readme", "GET", "/users"), ("readme", "POST", "/users/{id}")]
    assert all(k == "fastapi" for k, _, _ in routes(root, "b"))
    assert routes(root, "a", include_readme=False) == []


def test_files_without_frameworks_and_bad_files(tree):
    root = tree({"svc/x.py": "def get(): pass\n", "svc/y.py": "import fastapi\ndef (:\n", "svc/openapi.json": "{bad"})
    assert routes(root) == []


def test_catalog_stats(tree):
    root = tree({"a/main.py": FASTAPI, "b/app.py": FLASK, "c/README.md": "nothing"})
    data = catalog(discover(root, DEFAULTS), root, DEFAULTS)
    assert data["stats"] == {"endpoints": 9, "services": 2, "by_kind": {"fastapi": 6, "flask": 3}}
    assert data["services"] == {"a": 6, "b": 3}
