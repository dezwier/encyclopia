"""Neighborhood LLM providers: OpenAI through lfd-llm, and a fake for tests."""

from __future__ import annotations

from uuid import UUID

from app.features.knowledge_graph.identity import canonical_key_for
from app.features.platform.llm import app_errors, get_llm, record_fake
from app.features.platform.neighborhood_llm.core import (
    BUCKETS,
    PROMPT_NEIGHBORHOOD,
    PROMPT_SAMENESS,
    _distribute,
    _exclude_keys,
    _normalize_neighborhood,
    _normalize_sameness,
    _topic,
    _without_excluded,
    build_neighborhood_prompt,
    build_sameness_prompt,
)


class FakeNeighborhoodLLM:
    name = "fake"

    def __init__(self, *, user_id: UUID | None = None) -> None:
        self.user_id = user_id
        self.heartbeat = None

    def generate_neighborhood(self, topic: str, counts: dict[str, int]) -> tuple[dict, dict]:
        seed = topic.strip() or "Dinosaurs"
        key = canonical_key_for(seed)
        exclude = _exclude_keys(counts)
        sizes = _distribute(int(counts.get("total") or 16), int(counts.get("min_per_bucket") or 2))
        prefer = counts.get("prefer_buckets") if isinstance(counts.get("prefer_buckets"), list) else []
        if prefer:
            # Fill: bias toward underfilled buckets.
            sizes = {bucket: 0 for bucket in BUCKETS}
            remaining = int(counts.get("total") or 0)
            order = [bucket for bucket in prefer if bucket in sizes] + list(BUCKETS)
            index = 0
            while remaining > 0 and order:
                sizes[order[index % len(order)]] += 1
                remaining -= 1
                index += 1
        if "dinosaur" in key or key in {"dinosaurs", "dinosaur"}:
            pools = {
                "parents": [
                    _topic("Reptiles", "Cold-blooded vertebrates with scales that lay amniotic eggs."),
                    _topic("Animals", "Multicellular organisms that ingest organic matter for energy."),
                    _topic("Vertebrates", "Animals with a backbone or spinal column."),
                    _topic("Archosaurs", "Ruling reptiles that include dinosaurs, birds, and crocodilians."),
                ],
                "siblings": [
                    _topic("Mammals", "Warm-blooded vertebrates that nurse young with milk."),
                    _topic("Crocodilians", "Large aquatic reptiles with elongated snouts and armored skin."),
                    _topic("Birds", "Feathered vertebrates adapted for flight and nesting."),
                    _topic("Pterosaurs", "Flying reptiles of the Mesozoic with membranous wings."),
                ],
                "children": [
                    _topic("Theropods", "Bipedal dinosaurs that include many carnivores and bird ancestors."),
                    _topic("Sauropods", "Long-necked herbivorous dinosaurs with pillar-like limbs."),
                    _topic("Ornithischians", "Bird-hipped dinosaurs that were mostly plant eaters."),
                    _topic("Ceratopsians", "Horned plant-eating dinosaurs with frilled skulls."),
                    _topic("Stegosaurs", "Plated herbivorous dinosaurs with spiked tails."),
                    _topic("Ankylosaurs", "Armored plant-eating dinosaurs with clubbed or spiked tails."),
                ],
                "acquaintances": [
                    _topic("Paleontology", "The scientific study of prehistoric life through fossils."),
                    _topic("Fossils", "Preserved remains or traces of ancient organisms in rock."),
                    _topic("Mesozoic", "The geologic era spanning Triassic, Jurassic, and Cretaceous periods."),
                    _topic("Continental drift", "The gradual movement of Earth's landmasses over geologic time."),
                    _topic("Extinction", "The end of a species or larger group of organisms."),
                    _topic("Geology", "The study of Earth's physical structure and history."),
                ],
            }
            payload = {
                "focus": _topic("Dinosaurs", "Extinct Mesozoic reptiles known from fossils worldwide."),
                **{
                    bucket: _without_excluded(pools[bucket], exclude)[: sizes[bucket]]
                    for bucket in BUCKETS
                },
            }
        else:
            title = seed[:1].upper() + seed[1:] if seed else "Topic"
            payload = {
                "focus": _topic(title, f"A standalone subject covering {title.lower()}."),
                "parents": [
                    _topic(f"Field of {title}" if i == 1 else f"Domain of {title} {i}", f"A broader field around {title.lower()}.")
                    for i in range(1, sizes["parents"] + 1)
                ],
                "siblings": [
                    _topic(f"Sibling of {title} {index}", f"A peer subject beside {title.lower()}.")
                    for index in range(1, sizes["siblings"] + 1)
                ],
                "children": [
                    _topic(f"Part of {title} {index}", f"A narrower subject under {title.lower()}.")
                    for index in range(1, sizes["children"] + 1)
                ],
                "acquaintances": [
                    _topic(f"Related to {title} {index}", f"A neighboring subject near {title.lower()}.")
                    for index in range(1, sizes["acquaintances"] + 1)
                ],
            }
            for bucket in BUCKETS:
                payload[bucket] = _without_excluded(payload[bucket], exclude)[: sizes[bucket]]
        return _normalize_neighborhood(payload, counts), record_fake("neighborhood", self.user_id)

    def match_topics(self, candidates: list[dict]) -> tuple[dict, dict]:
        from app.features.knowledge_graph.identity import same_topic

        matches: dict[str, str | None] = {}
        for item in candidates:
            key = str(item.get("key") or "")
            existing = item.get("existing") or []
            name = str(item.get("name") or "")
            chosen = None
            for row in existing:
                if not isinstance(row, dict):
                    continue
                other = str(row.get("name") or "")
                # Exact key or morphological / media-suffix near-duplicate for tests.
                if canonical_key_for(other) == canonical_key_for(name) or same_topic(other, name):
                    chosen = str(row.get("id"))
                    break
            matches[key] = chosen
        return {"matches": matches}, record_fake("sameness", self.user_id)


class OpenAINeighborhoodLLM:
    name = "openai"

    def __init__(self, *, user_id: UUID | None = None) -> None:
        self.user_id = user_id
        self.heartbeat = None

    def generate_neighborhood(self, topic: str, counts: dict[str, int]):
        parsed, usage = self._json(build_neighborhood_prompt(topic, counts), PROMPT_NEIGHBORHOOD, "neighborhood")
        return _normalize_neighborhood(parsed, counts), usage

    def match_topics(self, candidates: list[dict]):
        parsed, usage = self._json(build_sameness_prompt(candidates), PROMPT_SAMENESS, "sameness")
        return _normalize_sameness(parsed), usage

    def _json(self, prompt: str, prompt_version: str, feature: str):
        if callable(self.heartbeat):
            self.heartbeat()
        with app_errors():
            result = get_llm().json(prompt, feature=feature, user_id=self.user_id, max_output_tokens=12288)
        parsed = result.value if isinstance(result.value, dict) else {}
        parsed.setdefault("schema_version", 1)
        parsed.setdefault("prompt_version", prompt_version)
        return parsed, result.usage
