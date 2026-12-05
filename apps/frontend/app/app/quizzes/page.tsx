"use client";

import { useEffect, useState } from "react";
import { BookOpenCheck, Loader2, RefreshCw, Sparkles } from "lucide-react";
import { generateQuiz, listDocuments } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import type { DocumentSource, QuizMode, QuizQuestion } from "../../lib/types";

export default function QuizzesPage() {
  const auth = useAuth();
  const [documents, setDocuments] = useState<DocumentSource[]>([]);
  const [selectedDocumentIds, setSelectedDocumentIds] = useState<number[]>([]);
  const [mode, setMode] = useState<QuizMode>("multiple_choice");
  const [questions, setQuestions] = useState<QuizQuestion[]>([]);
  // Selected option index per question index.
  const [answers, setAnswers] = useState<Record<number, number>>({});
  const [isGenerating, setIsGenerating] = useState(false);
  const [message, setMessage] = useState("");

  useEffect(() => {
    if (auth.token) {
      listDocuments(auth.token)
        .then(setDocuments)
        .catch((error) =>
          setMessage(error instanceof Error ? error.message : "Could not load documents."),
        );
    }
  }, [auth.token]);

  async function handleGenerate() {
    if (!auth.token) {
      return;
    }
    setIsGenerating(true);
    setMessage("");
    try {
      const nextQuestions = await generateQuiz(auth.token, selectedDocumentIds, mode);
      setQuestions(nextQuestions);
      setAnswers({});
      if (nextQuestions.length === 0) {
        setMessage("Quiz generation endpoint returned no questions yet.");
      }
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Quiz generation is not ready yet.");
      setQuestions([]);
    } finally {
      setIsGenerating(false);
    }
  }

  function toggleDocument(id: number) {
    setSelectedDocumentIds((current) =>
      current.includes(id) ? current.filter((item) => item !== id) : [...current, id],
    );
  }

  return (
    <section className="workspace-page">
      <div className="workspace-header">
        <div>
          <p className="eyebrow">Revision quiz</p>
          <h1>Practice with active recall.</h1>
          <p>Create Q&A or multiple-choice practice from selected documents.</p>
        </div>
        <button className="button button-dark" onClick={handleGenerate} disabled={isGenerating}>
          {isGenerating ? <Loader2 className="spin" size={17} /> : <Sparkles size={17} />}
          Generate quiz
        </button>
      </div>

      <div className="tool-layout">
        <aside className="tool-config">
          <h2>Quiz setup</h2>
          <div className="segmented-control">
            <button className={mode === "multiple_choice" ? "active" : ""} onClick={() => setMode("multiple_choice")}>
              Multiple choice
            </button>
            <button className={mode === "open_ended" ? "active" : ""} onClick={() => setMode("open_ended")}>
              Q&A
            </button>
          </div>
          <div className="mini-source-list">
            {documents.length > 0 ? (
              documents.map((document) => (
                <label key={document.id}>
                  <input
                    type="checkbox"
                    checked={selectedDocumentIds.includes(document.id)}
                    onChange={() => toggleDocument(document.id)}
                  />
                  {document.title || document.filename || `Document ${document.id}`}
                </label>
              ))
            ) : (
              <p className="empty-copy">Upload documents before generating source-specific quizzes.</p>
            )}
          </div>
        </aside>

        <div className="tool-results">
          {message ? <p className="workspace-status">{message}</p> : null}
          {questions.length > 0 ? (
            questions.map((question, index) => {
              const selected = answers[index];
              const answered = selected !== undefined;
              const hasKey = typeof question.correct_index === "number";
              return (
                <article className="question-card" key={question.id || index}>
                  <span>Question {index + 1}</span>
                  <h2>{question.question}</h2>
                  {question.options?.length ? (
                    <div className="option-list">
                      {question.options.map((option, optionIndex) => {
                        const isSelected = selected === optionIndex;
                        const isCorrect = hasKey && optionIndex === question.correct_index;
                        const state = !answered
                          ? ""
                          : isCorrect
                            ? "correct"
                            : isSelected
                              ? hasKey
                                ? "incorrect"
                                : "selected"
                              : "";
                        return (
                          <button
                            key={`${optionIndex}-${option}`}
                            className={state}
                            disabled={answered && hasKey}
                            aria-pressed={isSelected}
                            onClick={() => setAnswers((current) => ({ ...current, [index]: optionIndex }))}
                          >
                            {option}
                          </button>
                        );
                      })}
                    </div>
                  ) : (
                    <textarea placeholder="Write your answer..." />
                  )}
                  {question.explanation && (answered || !question.options?.length) ? (
                    <p>{question.explanation}</p>
                  ) : null}
                </article>
              );
            })
          ) : (
            <div className="empty-state">
              <BookOpenCheck size={28} />
              <h2>Generate a practice set</h2>
              <p>
                Select sources, choose a mode, and create a revision quiz. The
                page handles empty backend responses gracefully while the quiz
                service is completed.
              </p>
              <button className="button button-soft" onClick={handleGenerate}>
                <RefreshCw size={17} />
                Try endpoint
              </button>
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
