from __future__ import annotations

from dataclasses import dataclass, field

from .services.images import rewrite_image_url


@dataclass(frozen=True)
class PlantPreview:
    id: str
    popular_name: str
    scientific_name: str
    images: list[str] = field(default_factory=list)

    @classmethod
    def from_json(cls, d: dict) -> "PlantPreview":
        return cls(
            id=str(d.get("id", "")),
            popular_name=str(d.get("popular_name", "")),
            scientific_name=str(d.get("scientific_name", "")),
            images=[rewrite_image_url(str(i)) for i in d.get("images") or []],
        )


@dataclass(frozen=True)
class Plant(PlantPreview):
    additional_informations: dict[str, str] = field(default_factory=dict)

    @classmethod
    def from_json(cls, d: dict) -> "Plant":
        base = PlantPreview.from_json(d)
        return cls(
            id=base.id,
            popular_name=base.popular_name,
            scientific_name=base.scientific_name,
            images=base.images,
            additional_informations={
                str(k): str(v) for k, v in (d.get("additional_informations") or {}).items()
            },
        )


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


@dataclass(frozen=True)
class PlantPage:
    data: list[PlantPreview]
    has_more: bool
    last_key: str | None
