from __future__ import annotations

from dataclasses import dataclass, field

from .services.images import resolve_image


@dataclass(frozen=True)
class PlantPreview:
    id: str
    popular_name: str
    scientific_name: str
    images: list[str] = field(default_factory=list)

    @classmethod
    def from_json(cls, d: dict) -> "PlantPreview":
        pid = str(d.get("id", ""))
        return cls(
            id=pid,
            popular_name=str(d.get("popular_name", "")),
            scientific_name=str(d.get("scientific_name", "")),
            images=[resolve_image(pid, str(i)) for i in d.get("images") or []],
        )


@dataclass(frozen=True)
class Plant(PlantPreview):
    additional_informations: dict[str, str] = field(default_factory=dict)
    updated_at: int = 0

    @classmethod
    def from_json(cls, d: dict) -> "Plant":
        base = PlantPreview.from_json(d)
        try:
            updated = int(d.get("updated_at") or 0)
        except (TypeError, ValueError):
            updated = 0
        return cls(
            id=base.id,
            popular_name=base.popular_name,
            scientific_name=base.scientific_name,
            images=base.images,
            additional_informations={
                str(k): str(v) for k, v in (d.get("additional_informations") or {}).items()
            },
            updated_at=updated,
        )

    def to_json(self) -> dict:
        return {
            "id": self.id,
            "popular_name": self.popular_name,
            "scientific_name": self.scientific_name,
            "images": list(self.images),  # ja resolvidas (idempotente ao reler)
            "additional_informations": dict(self.additional_informations),
            "updated_at": self.updated_at,
        }


@dataclass(frozen=True)
class PlantInformation:
    field_name: str
    order: int
    description: str

    @classmethod
    def from_json(cls, d: dict) -> "PlantInformation":
        return cls(
            field_name=str(d.get("field_name", "")),
            order=int(d.get("order") or 0),
            description=str(d.get("description", "")),
        )

    def to_json(self) -> dict:
        return {"field_name": self.field_name, "order": self.order, "description": self.description}


@dataclass(frozen=True)
class PlantPage:
    data: list[PlantPreview]
    has_more: bool
    last_key: str | None
