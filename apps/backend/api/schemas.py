"""
Pydantic schemas for API request/response models.
"""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, EmailStr, Field, ConfigDict, field_validator


def _validate_bcrypt_password(value: str) -> str:
    """Keep passwords inside bcrypt's 72-byte input limit."""
    if len(value.encode("utf-8")) > 72:
        raise ValueError("Password must be 72 bytes or fewer")
    return value


# ============================================================================
# User Schemas
# ============================================================================

class UserBase(BaseModel):
    """Base user schema with common fields."""
    email: EmailStr
    full_name: str = Field(..., min_length=1, max_length=255)
    is_active: bool = True


class UserCreate(UserBase):
    """Schema for user registration."""
    password: str = Field(..., min_length=8, max_length=128)

    @field_validator("password")
    @classmethod
    def validate_password_length(cls, value: str) -> str:
        return _validate_bcrypt_password(value)


class UserLogin(BaseModel):
    """Schema for user login."""
    email: EmailStr
    password: str

    @field_validator("password")
    @classmethod
    def validate_password_length(cls, value: str) -> str:
        return _validate_bcrypt_password(value)


class UserUpdate(BaseModel):
    """Schema for user profile updates."""
    full_name: Optional[str] = Field(None, min_length=1, max_length=255)
    preferences: Optional[Dict[str, Any]] = None


class UserResponse(UserBase):
    """Schema for user response."""
    id: int
    created_at: datetime
    updated_at: datetime
    
    model_config = ConfigDict(from_attributes=True)


class Token(BaseModel):
    """JWT token schema."""
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class TokenData(BaseModel):
    """Token payload schema."""
    user_id: int
    email: str


# ============================================================================
# Document Schemas
# ============================================================================

class DocumentStatus(str, Enum):
    """Document processing status."""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class DocumentBase(BaseModel):
    """Base document schema."""
    title: str = Field(..., min_length=1, max_length=500)
    description: Optional[str] = None
    tags: List[str] = Field(default_factory=list)


class DocumentCreate(DocumentBase):
    """Schema for document upload."""
    pass


class DocumentResponse(DocumentBase):
    """Schema for document response."""
    id: int
    user_id: int
    file_path: str
    file_size: int
    file_type: str
    status: DocumentStatus
    chunk_count: int = 0
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    
    model_config = ConfigDict(from_attributes=True)


class DocumentListResponse(BaseModel):
    """Schema for document list response."""
    documents: List[DocumentResponse]
    total: int
    page: int = 1
    page_size: int = 20


# ============================================================================
# Conversation Schemas
# ============================================================================

class ConversationBase(BaseModel):
    """Base conversation schema."""
    title: str = Field(..., min_length=1, max_length=500)


class ConversationCreate(ConversationBase):
    """Schema for conversation creation."""
    document_ids: List[int] = Field(default_factory=list)


class ConversationResponse(ConversationBase):
    """Schema for conversation response."""
    id: int
    user_id: int
    document_ids: List[int]
    message_count: int = 0
    created_at: datetime
    updated_at: datetime
    
    model_config = ConfigDict(from_attributes=True)


class ConversationListResponse(BaseModel):
    """Schema for conversation list response."""
    conversations: List[ConversationResponse]
    total: int
    page: int = 1
    page_size: int = 20


# ============================================================================
# Message Schemas
# ============================================================================

class MessageRole(str, Enum):
    """Message role types."""
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


class Citation(BaseModel):
    """Citation reference for retrieved chunks."""
    chunk_id: str
    document_id: int
    document_title: str
    page_number: Optional[int] = None
    section: Optional[str] = None
    content: str
    score: float


class MessageBase(BaseModel):
    """Base message schema."""
    role: MessageRole
    content: str


class MessageCreate(MessageBase):
    """Schema for message creation."""
    conversation_id: Optional[int] = None
    metadata: Optional[Dict[str, Any]] = None


class MessageResponse(MessageBase):
    """Schema for message response."""
    id: int
    conversation_id: int
    citations: List[Citation] = Field(default_factory=list)
    metadata: Optional[Dict[str, Any]] = None
    created_at: datetime
    
    model_config = ConfigDict(from_attributes=True)


class ConversationDetailResponse(ConversationResponse):
    """Schema for a conversation with its ordered messages."""
    messages: List[MessageResponse] = Field(default_factory=list)


class ChatRequest(BaseModel):
    """Schema for chat request."""
    message: str = Field(..., min_length=1, max_length=5000)
    conversation_id: Optional[int] = None
    document_ids: List[int] = Field(default_factory=list)
    stream: bool = True


class ChatResponse(BaseModel):
    """Schema for chat response."""
    message_id: int
    conversation_id: int
    content: str
    citations: List[Citation] = Field(default_factory=list)
    sources: List[Dict[str, str]] = Field(default_factory=list)
    metadata: Optional[Dict[str, Any]] = None


# ============================================================================
# Quiz Schemas
# ============================================================================

class QuestionType(str, Enum):
    """Question types."""
    OPEN_ENDED = "open_ended"
    MULTIPLE_CHOICE = "multiple_choice"


class BloomLevel(str, Enum):
    """Bloom's taxonomy levels."""
    REMEMBER = "remember"
    UNDERSTAND = "understand"
    APPLY = "apply"
    ANALYZE = "analyze"
    EVALUATE = "evaluate"
    CREATE = "create"


class QuizQuestion(BaseModel):
    """Quiz question schema."""
    type: QuestionType
    bloom_level: BloomLevel
    question: str
    options: List[str] = Field(default_factory=list)
    correct_index: Optional[int] = None
    explanation: Optional[str] = None
    rubric: List[str] = Field(default_factory=list)


class QuizRequest(BaseModel):
    """Schema for quiz generation request."""
    topic: str = Field(..., min_length=1, max_length=500)
    question_count: int = Field(5, ge=1, le=20)
    bloom_level: Optional[BloomLevel] = None
    question_type: Optional[QuestionType] = None  # None: mix of types
    document_ids: List[int] = Field(default_factory=list)


class QuizResponse(BaseModel):
    """Schema for quiz response."""
    quiz_id: int
    questions: List[QuizQuestion]
    metadata: Optional[Dict[str, Any]] = None


class QuizAnswer(BaseModel):
    """Schema for quiz answer submission."""
    question_index: int
    answer: str


class QuizEvaluation(BaseModel):
    """Schema for quiz evaluation."""
    question_index: int
    is_correct: bool
    score: float = Field(..., ge=0.0, le=1.0)
    feedback: str
    correct_answer: Optional[str] = None


# ============================================================================
# Search Schemas
# ============================================================================

class SearchResult(BaseModel):
    """Web search result."""
    title: str
    url: str
    snippet: str
    source: str
    relevance_score: Optional[float] = None


class WebSearchRequest(BaseModel):
    """Schema for web search request."""
    query: str = Field(..., min_length=1, max_length=1000)
    max_results: int = Field(5, ge=1, le=20)


class WebSearchResponse(BaseModel):
    """Schema for web search response."""
    query: str
    results: List[SearchResult]
    summary: Optional[str] = None


# ============================================================================
# User Progress Schemas
# ============================================================================

class TopicMastery(BaseModel):
    """Topic mastery information."""
    topic: str
    mastery_score: float = Field(..., ge=0.0, le=1.0)
    questions_attempted: int
    questions_correct: int
    last_reviewed: Optional[datetime] = None


class UserProgressResponse(BaseModel):
    """Schema for user learning progress."""
    user_id: int
    total_documents: int
    total_conversations: int
    total_quizzes: int
    average_score: float
    topic_mastery: List[TopicMastery] = Field(default_factory=list)
    weak_topics: List[str] = Field(default_factory=list)
    recommended_topics: List[str] = Field(default_factory=list)
