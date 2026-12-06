;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Lightweight zero-dependency test harness so engine tests run on bare SBCL
;;;; even before Quicklisp is bootstrapped.
;;;;
;;;; ==========================================================================
;;;; GUIA DIDÁTICO DO MÓDULO (PT-BR)
;;;; ==========================================================================
;;;; Este arquivo define o pacote `micropolis-cl.tests' e um mini-framework de
;;;; testes automatizados sem nenhuma dependência externa (zero-dependency),
;;;; inspirado na seção de testes do livro "Practical Common Lisp".
;;;;
;;;; Por que implementar o próprio harness em ~40 linhas?
;;;; - Permite rodar toda a suíte de testes diretamente em um SBCL limpo, mesmo
;;;;   sem Quicklisp ou bibliotecas como FiveAM/Rove instaladas.
;;;;
;;;; Conceitos de Common Lisp demonstrados aqui:
;;;; 1. Variáveis especiais (escopo dinâmico com `defvar'):
;;;;    `*tests*', `*pass-count*', `*fail-count*' e `*current-test*' usam a
;;;;    convenção "earmuffs" (`*...*'). Em Common Lisp, religar uma variável
;;;;    especial com `let' altera seu valor apenas durante a extensão dinâmica
;;;;    daquele bloco (incluindo todas as funções chamadas dentro dele) e
;;;;    restaura o valor anterior automaticamente ao sair.
;;;;    - `run-all-tests' zera `*pass-count*' e `*fail-count*' dinamicamente.
;;;;    - Cada função gerada por `deftest' religa `*current-test*' com seu
;;;;      próprio nome para que `check' saiba reportar qual teste falhou.
;;;;
;;;; 2. Macros em tempo de compilação (`deftest` e `check`):
;;;;    - `deftest' usa backquote (`` ` ``), vírgula (`,`) e splicing (`,@`)
;;;;      para expandir em `(progn (defun ...) (pushnew ...) ...)`, definindo
;;;;      uma função chamável no REPL e registrando-a automaticamente em `*tests*'.
;;;;      Observação: como o corpo `,@body' fica dentro de `(let ((*current-test* ...)) ...)`,
;;;;      uma string no início do corpo de `deftest' NÃO atua como docstring do `defun'.
;;;;    - `check' só é possível como macro (e não função) porque precisa tanto
;;;;      avaliar `form' quanto preservar a expressão-fonte não avaliada `',form'
;;;;      para imprimi-la em `*error-output*' caso a asserção falhe.

(defpackage #:micropolis-cl.tests
  (:use #:cl #:micropolis-cl.engine)
  (:documentation "Suíte de testes automatizados e mini-framework zero-dependency do MicropolisCL.")
  (:export #:deftest
           #:check
           #:run-all-tests))

(in-package #:micropolis-cl.tests)

(defvar *tests* nil
  "Lista dos símbolos das funções de teste registradas por `deftest' (em ordem inversa de definição).")
(defvar *pass-count* 0
  "Contador dinâmico de asserções `check' bem-sucedidas durante a execução atual.")
(defvar *fail-count* 0
  "Contador dinâmico de asserções `check' que falharam durante a execução atual.")
(defvar *current-test* nil
  "Símbolo do teste atualmente em execução, religado dinamicamente por cada `deftest'.")

(defmacro deftest (name () &body body)
  "Define uma função de teste sem argumentos chamada NAME e a registra em `*tests*'.
Religa dinamicamente `*current-test*' para NAME durante a execução de BODY,
permitindo diagnósticos precisos quando uma asserção `check' falhar."
  `(progn
     (defun ,name ()
       (let ((*current-test* ',name))
         ,@body))
     (pushnew ',name *tests*)
     ',name))

(defmacro check (form &optional message)
  "Avalia a expressão booleana FORM; incrementa `*pass-count*' se verdadeira ou
incrementa `*fail-count*' e imprime diagnóstico com `*current-test*', a forma
original FORM e MESSAGE opcional em `*error-output*' caso seja falsa."
  `(if ,form
       (incf *pass-count*)
       (progn
         (incf *fail-count*)
         (format *error-output* "~&FAIL [~A]: ~S~@[ — ~A~]~%"
                 *current-test* ',form ,message))))

(defun run-all-tests ()
  "Executa todos os testes registrados em `*tests*' na ordem de definição.
Religa `*pass-count*' e `*fail-count*' em escopo dinâmico, exibe o resumo
final na saída padrão e retorna T se não houve falhas (ou NIL caso contrário)."
  (let ((*pass-count* 0)
        (*fail-count* 0))
    (dolist (test-fn (reverse *tests*))
      (format t "~&Running ~A...~%" test-fn)
      (funcall test-fn))
    (format t "~&========================================~%")
    (format t "Results: ~D passed, ~D failed~%" *pass-count* *fail-count*)
    (format t "========================================~%")
    (zerop *fail-count*)))
