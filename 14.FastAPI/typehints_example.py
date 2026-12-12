from enum import Enum
from typing import Any

from fastapi import FastAPI, HTTPException, Path, Query, status
from pydantic import BaseModel, Field

app = FastAPI(title="FastAPI Type Hints 範例", version="1.0.0")


# 1. 路徑參數
@app.get("/items/{item_id}")
def read_item(
    item_id: int = Path(title="商品 ID", ge=1),
) -> dict[str, int]:
    return {"item_id": item_id}


# 2. 查詢參數（str | None 表示可選）
@app.get("/search/")
def search_items(
    q: str | None = Query(default=None, max_length=50),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=10, ge=1, le=100),
) -> dict[str, Any]:
    return {"items": [], "query": q, "skip": skip, "limit": limit}


# 3. 請求體 Pydantic 模型
class Item(BaseModel):
    name: str = Field(min_length=1, max_length=100, description="商品名稱")
    description: str | None = Field(default=None, description="商品描述")
    price: float = Field(gt=0, description="商品價格")
    tax: float | None = Field(default=None, ge=0, description="稅金")


@app.post("/items/", response_model=Item, status_code=status.HTTP_201_CREATED)
def create_item(item: Item) -> Item:
    return item


# 4. 部分更新：欄位皆為可選
class ItemUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    price: float | None = Field(default=None, gt=0)


@app.patch("/items/{item_id}")
def update_item(item_id: int, item: ItemUpdate) -> dict[str, Any]:
    return {"item_id": item_id, **item.model_dump(exclude_none=True)}


# 5. 列舉型別
class OrderStatus(str, Enum):
    pending = "pending"
    shipped = "shipped"
    delivered = "delivered"
    cancelled = "cancelled"


@app.post("/orders/")
def create_order(
    order_id: str,
    order_status: OrderStatus = OrderStatus.pending,
) -> dict[str, str]:
    return {"order_id": order_id, "status": order_status.value}


# 6. 回傳 list[dict]
@app.get("/users/")
def read_users() -> list[dict[str, Any]]:
    return [
        {"user_id": 1, "name": "Alice"},
        {"user_id": 2, "name": "Bob"},
    ]


# 7. HTTPException
@app.get("/legacy/{item_id}")
def read_legacy_item(item_id: int) -> dict[str, Any]:
    if item_id > 100:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="項目 ID 不能大於 100",
        )
    return {"item_id": item_id, "name": "Legacy Item"}


# 8. 巢狀模型
class Metadata(BaseModel):
    author: str
    created_at: str


class Article(BaseModel):
    title: str
    content: str
    tags: list[str] = Field(default_factory=list)
    metadata: Metadata | None = None


@app.post("/articles/", response_model=Article)
def create_article(article: Article) -> Article:
    return article
