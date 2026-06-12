# math_server.py
import math

import numexpr
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("Math")


@mcp.tool()
def calculate(expression: str) -> str:
    """ALWAYS use this tool to calculate mathematical expressions using basic arithmetic operations.

    IMPORTANT RESTRICTIONS - The expression must NOT contain:
    - Square brackets [ ] or list syntax
    - Python functions like sum(), max(), min(), etc.
    - Colons : or semicolons ;
    - Double underscores __
    - Attribute access with dots (except for numbers like 1.5)

    ALLOWED operations:
    - Basic arithmetic: +, -, *, /, ** (power), % (modulo)
    - Parentheses ( ) for grouping
    - Mathematical constants: pi, e
    - Numbers (integers and floats)

    Examples:
        "37593 * 67" for multiplication
        "37593**(1/5)" for fifth root
        "(3.1 + 2.4 + 1.3 + 0.5 + (-0.2) + (-1.3) + (-2.1)) / 7" for average of numbers
        "2 * pi * 5" for circumference of circle with radius 5

    For averages: explicitly write out the sum using + operators, then divide by count.
    """
    local_dict = {"pi": math.pi, "e": math.e}
    return str(
        numexpr.evaluate(
            expression.strip(),
            global_dict={},
            local_dict=local_dict,
        )
    )


if __name__ == "__main__":
    mcp.run(transport="stdio")
