# These tests stay with the evaluator. They run unchanged on both sides of every change.
include(joinpath(pwd(), "src", "JuliaSyntax.jl"))

stream = JuliaSyntax.ParseStream("(x, y \nz", version=v"1.6")
JuliaSyntax.parse!(stream, rule=:all)
d = first(stream.diagnostics)
message = d.message == "Expected `)` or `,`" && d.first_byte == 6 && d.last_byte == 5
println("CHECK\tmessage\t", message)

using .JuliaSyntax: kind, @K_str
J = JuliaSyntax
node(text) = J.parsestmt(J.SyntaxNode, text)
function errors(text)
    s = JuliaSyntax.ParseStream(text)
    JuliaSyntax.parse!(s, rule=:all)
    return any(x -> x.level === :error, s.diagnostics)
end

# One focused request check per dated checkout. These do not replace upstream test suites.
function request(n)
    if n == 393
        expr = J.parseall(Expr, "a +\n\n>:", ignore_errors=true)
        return expr.args[end] == Expr(:call, :+, :a, Symbol(">:"))
    elseif n == 397
        return message
    elseif n == 452
        xs = [J.parsestmt(J.GreenNode, t) for t in ("f(x) = x + 2", "f(x) = x + 2", "x + 2")]
        return xs[1] == xs[2] && hash(xs[1]) == hash(xs[2]) && xs[1] != xs[3]
    elseif n == 478
        return !errors("≔ = 1") && J.parsestmt(Expr, "≔") == Symbol("≔")
    elseif n == 480
        return string(kind(node("`str`"))) == "cmdstring"
    elseif n == 495
        return J.parseall(Expr, "a\n\nx;y").args[3] == LineNumberNode(3)
    elseif n == 497
        return errors("f(x for x = xs a)") && !errors("f(x for x = xs)")
    elseif n == 518
        return all(tags[(case,:statement)] == :other for case in ("call","bracket","paren"))
    elseif n == 523
        return all(kind(x) == K"Identifier" for x in J.children(node("a + b"))) &&
            length(J.children(node("a + b"))) == 3
    elseif n == 538
        return all(tags[("array_comment",mode)] == :other &&
                   tags[("function_comment",mode)] == :block for mode in (:all,:statement))
    elseif n == 566
        return all(tags[("let_comment",mode)] == :other for mode in (:all,:statement))
    elseif n == 583
        tree = node("A.x\"str\"")
        view = sprint(io -> show(io, MIME("text/x.sexpression"), tree))
        return view == """(macrocall (. A @x_str) (string-r "str"))"""
    end
    error("Unknown request")
end

cases = [
    ("call", "f(1, "),
    ("bracket", "[x "),
    ("paren", "( "),
    ("function_comment", "function f()\nbody #comment"),
    ("array_comment", "a = [\n1,\n2, #comment"),
    ("let_comment", "let x = 1 # comment"),
    ("complete", "f(1, 2) # comment"),
    ("mismatched", "[x)"),
    ("let", "let x = 1"),
]
tags = Dict{Tuple{String,Symbol},Symbol}()
for (name, text) in cases
    for mode in (:statement, :all)
        tree = JuliaSyntax.core_parser_hook(text, "example", 1, 0, mode)[1]
        if mode == :all
            @assert tree.head == :toplevel
            tree = tree.args[end]
        end
        tags[(name,mode)] = Base.incomplete_tag(tree)
        println("CHECK\t", name, "_", mode, "\t", tags[(name,mode)])
    end
end
println("CHECK\trequest\t", request(change_number))
