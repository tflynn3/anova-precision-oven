"""Base entity for the Anova Precision Oven integration."""

from __future__ import annotations

from homeassistant.helpers.entity import Entity, EntityDescription
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import AnovaOvenCoordinator


class AnovaOvenEntity(CoordinatorEntity[AnovaOvenCoordinator], Entity):
    """Base entity for Anova Precision Oven."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: AnovaOvenCoordinator) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self._attr_device_info = coordinator.device_info
        self._attr_unique_id = coordinator.device_id

    @property
    def available(self) -> bool:
        """Return if entity is available."""
        return self.coordinator.data is not None and super().available


class AnovaOvenDescriptionEntity(AnovaOvenEntity):
    """Base entity for Anova Precision Oven with entity description."""

    def __init__(
        self,
        coordinator: AnovaOvenCoordinator,
        description: EntityDescription,
    ) -> None:
        """Initialize the entity with a description."""
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{coordinator.device_id}_{description.key}"
