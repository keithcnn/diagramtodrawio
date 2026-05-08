from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple


Point = Tuple[float, float]


@dataclass
class Label:
    text: str
    bbox: Tuple[int, int, int, int]
    confidence: float = 1.0


@dataclass
class Node:
    id: str
    kind: str
    bbox: Tuple[int, int, int, int]
    label: Optional[str] = None
    confidence: float = 1.0


@dataclass
class Edge:
    id: str
    source: str
    target: str
    points: List[Point] = field(default_factory=list)
    label: Optional[str] = None
    confidence: float = 1.0


@dataclass
class DiagramGraph:
    width: int
    height: int
    nodes: List[Node] = field(default_factory=list)
    edges: List[Edge] = field(default_factory=list)
    labels: List[Label] = field(default_factory=list)
    metadata: Dict[str, str] = field(default_factory=dict)


@dataclass
class ValidationIssue:
    code: str
    severity: str
    message: str
