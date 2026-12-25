"""成员 B：读取并切分文档，建立字符级 TF-IDF 索引，保留来源。"""


def search_materials(query: str, top_k: int = 3) -> list[dict]:
    """片段字段：text、source、page、chunk_id、score。"""
    raise NotImplementedError("资料检索尚未实现")
