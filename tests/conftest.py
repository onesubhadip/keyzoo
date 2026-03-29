import pytest
import pygame


@pytest.fixture(scope="session", autouse=True)
def pygame_init():
    """Initialise pygame once for the whole test session."""
    pygame.init()
    yield
    pygame.quit()
