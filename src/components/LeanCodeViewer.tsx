'use client'

import { useEffect, useRef } from 'react'
import { XMarkIcon, CodeBracketIcon } from '@heroicons/react/24/outline'

interface LeanCodeViewerProps {
    content: string
    filePath?: string
    fileName?: string
    lineNumber?: number       // 目标行号（1-indexed）
    startLine?: number        // 内容起始行号（1-indexed）
    endLine?: number          // 内容结束行号
    totalLines?: number       // 文件总行数
    nodeName?: string
    nodeKind?: string
    onClose: () => void
    hideHeader?: boolean      // 隐藏顶部 header
}

// Lean 关键字分类
const KEYWORDS = new Set(['theorem', 'lemma', 'def', 'definition', 'structure', 'class', 'instance', 'axiom', 'example', 'inductive', 'where', 'by', 'sorry', 'have', 'let', 'show', 'fun', 'match', 'with', 'if', 'then', 'else', 'do', 'return', 'for', 'in', 'open', 'variable', 'namespace', 'end', 'import', 'section', 'private', 'protected', 'partial', 'unsafe', 'noncomputable'])
const TYPES = new Set(['Prop', 'Type', 'Sort', 'Set', 'Nat', 'Int', 'Bool', 'String', 'List', 'Option', 'True', 'False', 'Unit', 'Empty', 'Fin', 'Array', 'IO'])
const TACTICS = new Set(['rfl', 'rw', 'simp', 'exact', 'apply', 'intro', 'intros', 'cases', 'induction', 'constructor', 'use', 'ext', 'congr', 'trivial', 'ring', 'linarith', 'norm_num', 'decide', 'omega', 'aesop', 'contradiction', 'exfalso', 'absurd', 'push_neg', 'by_contra', 'by_cases', 'rcases', 'obtain', 'refine', 'calc', 'conv', 'gcongr', 'positivity', 'nlinarith', 'polyrith', 'norm_cast', 'assumption', 'trivial', 'done', 'sorry'])

/**
 * 高亮单行代码，返回 React 节点数组
 */
function highlightLine(line: string): React.ReactNode[] {
    const result: React.ReactNode[] = []

    // 检查是否是注释行
    const commentIndex = line.indexOf('--')
    if (commentIndex !== -1) {
        // 注释前的部分
        if (commentIndex > 0) {
            result.push(...tokenizeLine(line.substring(0, commentIndex)))
        }
        // 注释部分
        result.push(
            <span key={`comment-${commentIndex}`} className="text-gray-500">
                {line.substring(commentIndex)}
            </span>
        )
        return result
    }

    return tokenizeLine(line)
}

/**
 * 将代码行分词并高亮
 */
function tokenizeLine(line: string): React.ReactNode[] {
    const result: React.ReactNode[] = []
    // 匹配：标识符、数字、字符串、操作符、空白等
    const regex = /([a-zA-Z_][a-zA-Z0-9_']*)|(\d+)|("(?:[^"\\]|\\.)*")|('(?:[^'\\]|\\.)*')|(\s+)|(.)/g
    let match
    let key = 0

    while ((match = regex.exec(line)) !== null) {
        const [text, ident, num, str, char, space, other] = match

        if (ident) {
            // 标识符 - 检查是否是关键字
            if (KEYWORDS.has(ident)) {
                result.push(<span key={key++} className="text-purple-400">{ident}</span>)
            } else if (TYPES.has(ident)) {
                result.push(<span key={key++} className="text-cyan-400">{ident}</span>)
            } else if (TACTICS.has(ident)) {
                result.push(<span key={key++} className="text-yellow-400">{ident}</span>)
            } else {
                result.push(<span key={key++}>{ident}</span>)
            }
        } else if (num) {
            result.push(<span key={key++} className="text-orange-400">{num}</span>)
        } else if (str || char) {
            result.push(<span key={key++} className="text-green-400">{text}</span>)
        } else {
            result.push(<span key={key++}>{text}</span>)
        }
    }

    return result
}

/**
 * 渲染代码行
 */
function renderLines(
    code: string,
    startLine: number = 1,
    targetLine?: number
): React.ReactNode[] {
    const lines = code.split('\n')
    const maxLineDigits = String(startLine + lines.length - 1).length
    const lineNumWidth = Math.max(3, maxLineDigits + 1)

    return lines.map((line, i) => {
        const actualLineNumber = startLine + i
        const isTargetLine = targetLine !== undefined && actualLineNumber === targetLine

        return (
            <div
                key={i}
                data-line={actualLineNumber}
                className={`flex ${isTargetLine ? 'bg-yellow-500/20 border-l-2 border-yellow-400' : ''}`}
            >
                <span
                    className={`select-none text-right pr-2 flex-shrink-0 ${isTargetLine ? 'text-yellow-400' : 'text-gray-600'}`}
                    style={{ width: `${lineNumWidth}ch` }}
                >
                    {actualLineNumber}
                </span>
                <span className="flex-1 whitespace-pre">
                    {highlightLine(line)}
                </span>
            </div>
        )
    })
}

export function LeanCodeViewer({
    content,
    filePath,
    fileName: fileNameProp,
    lineNumber,
    startLine = 1,
    endLine,
    totalLines,
    nodeName,
    nodeKind,
    onClose,
    hideHeader = false,
}: LeanCodeViewerProps) {
    const fileName = fileNameProp || filePath?.split('/').pop() || 'code.lean'
    const codeContainerRef = useRef<HTMLDivElement>(null)

    // 自动滚动到目标行
    useEffect(() => {
        if (codeContainerRef.current && lineNumber && startLine) {
            const targetElement = codeContainerRef.current.querySelector(
                `[data-line="${lineNumber}"]`
            )
            if (targetElement) {
                targetElement.scrollIntoView({ block: 'center', behavior: 'smooth' })
            }
        }
    }, [content, lineNumber, startLine])

    return (
        <div className="h-full flex flex-col bg-[#0d1117]">
            {/* Header */}
            {!hideHeader && (
            <div className="h-8 border-b border-white/10 flex items-center justify-between px-3 bg-black/50 flex-shrink-0">
                <div className="flex items-center gap-2 min-w-0">
                    <span className="text-xs text-white/60 flex items-center gap-1">
                        <CodeBracketIcon className="w-3 h-3" />
                        Code
                    </span>
                    <span className="text-white/20">|</span>
                    <span className="text-cyan-400 text-xs font-mono truncate">
                        {fileName}
                    </span>
                    {lineNumber && (
                        <span className="text-white/40 text-xs">
                            :{lineNumber}
                        </span>
                    )}
                    {totalLines && (
                        <span className="text-white/20 text-xs">
                            ({startLine}-{endLine} / {totalLines})
                        </span>
                    )}
                </div>
                <button
                    onClick={onClose}
                    className="p-1 hover:bg-white/10 rounded transition-colors"
                >
                    <XMarkIcon className="w-3 h-3 text-white/40" />
                </button>
            </div>
            )}

            {/* Node info */}
            {nodeName && (
                <div className="px-3 py-2 border-b border-white/10 bg-black/30">
                    <div className="flex items-center gap-2">
                        {nodeKind && (
                            <span className="text-purple-400 text-xs font-medium">
                                {nodeKind}
                            </span>
                        )}
                        <span className="text-white/80 text-sm font-mono break-all">
                            {nodeName}
                        </span>
                    </div>
                </div>
            )}

            {/* Code content */}
            <div ref={codeContainerRef} className="flex-1 overflow-auto">
                <pre className="p-2 text-xs font-mono text-white/90 leading-relaxed">
                    {renderLines(content, startLine, lineNumber)}
                </pre>
            </div>
        </div>
    )
}

export default LeanCodeViewer
