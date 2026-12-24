# [手写] 来源：本人手写项目接口单元测试，未使用 AI 辅助

# 只传必填字段也能建
def test_create_project_minimal(client):
    # Arrange
    data = {
        "name": "jit-test", "git_url": "https://github.com/houjie/jit-test.git",
    }
    # Act
    r = client.post("/projects/", json=data)
    # Assert
    assert r.status_code == 200
    saved = r.json()
    assert saved["id"] > 0
    assert saved["name"] == "jit-test"
    assert saved["git_url"] == "https://github.com/houjie/jit-test.git"
    assert saved["owner"] is None
    assert saved["description"] is None
    assert client.get(f"/projects/{saved['id']}").json()["name"] == "jit-test"

# 四个字段都传时全部落库
def test_create_project_full(client):
    # Arrange
    data = {
        "name": "jit-test-2", "git_url": "https://github.com/houjie/jit-test-2.git",
        "owner": "侯洁", "description": "后端测试",
    }
    # Act
    r = client.post("/projects/", json=data)
    # Assert
    assert r.status_code == 200
    for k, v in data.items():
        assert r.json()[k] == v
    assert client.get(f"/projects/{r.json()['id']}").json()["owner"] == "侯洁"

# 空 body 直接 422
def test_create_project_empty_body(client):
    # Arrange
    body = {}
    # Act
    r = client.post("/projects/", json=body)
    # Assert
    assert r.status_code == 422

# 只有 name 少了 git_url，也是 422
def test_create_project_only_name(client):
    # Arrange
    body = {"name": "only-name"}
    # Act
    r = client.post("/projects/", json=body)
    # Assert
    assert r.status_code == 422

# 空库是 []，插两条后按插入顺序返回
def test_list_projects(client):
    # Arrange
    assert client.get("/projects/").json() == []
    for name in ["test-a", "test-b"]:
        client.post("/projects/", json={"name": name, "git_url": f"https://github.com/houjie/{name}.git"})
    # Act
    resp = client.get("/projects/")
    # Assert
    assert resp.status_code == 200
    assert [p["name"] for p in resp.json()] == ["test-a", "test-b"]

# 查个不存在的 id
def test_read_project_not_found(client):
    # Arrange
    pid = 99999
    # Act
    r = client.get(f"/projects/{pid}")
    # Assert
    assert r.status_code == 404
    assert r.json()["detail"] == "项目不存在"

# 不存在的 id 拿去更新，404
def test_update_project_big_id(client):
    # Arrange
    pid = 99999
    payload = {"name": "x", "git_url": "https://github.com/houjie/x.git"}
    # Act
    r = client.put(f"/projects/{pid}", json=payload)
    # Assert
    assert r.status_code == 404

# 负数 id 更新，也是 404
def test_update_project_negative_id(client):
    # Arrange
    payload = {"name": "x", "git_url": "https://github.com/houjie/x.git"}
    # Act
    r = client.put("/projects/-1", json=payload)
    # Assert
    assert r.status_code == 404

# id 为 0 更新，还是 404
def test_update_project_zero_id(client):
    # Arrange
    payload = {"name": "x", "git_url": "https://github.com/houjie/x.git"}
    # Act
    r = client.put("/projects/0", json=payload)
    # Assert
    assert r.status_code == 404

# 四个字段一起改，旧名字不能留着
def test_update_project(client, sample_data):
    # Arrange
    pid = sample_data["project"].id
    new_data = {
        "name": "renamed", "git_url": "https://github.com/houjie/new.git",
        "owner": "bob", "description": "changed",
    }
    # Act
    r = client.put(f"/projects/{pid}", json=new_data)
    # Assert
    assert r.status_code == 200
    for key, val in new_data.items():
        assert client.get(f"/projects/{pid}").json()[key] == val
    assert client.get(f"/projects/{pid}").json()["name"] != "demo-project"

# 删掉再查就没了，再删一次报 404
def test_delete_project(client, sample_data):
    # Arrange
    pid = sample_data["project"].id
    # Act
    first = client.delete(f"/projects/{pid}")
    # Assert
    assert first.json() == {"message": "删除成功"}
    assert client.get(f"/projects/{pid}").status_code == 404
    assert client.delete(f"/projects/{pid}").status_code == 404