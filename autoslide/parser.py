import re
import sys
import os
from typing import List, Dict, Tuple
from tqdm import tqdm

from .models import Block, BlockType
from . import figures, flowcharts, structures
from .theme import default_theme


class MarkdownBeamerParser:
    def __init__(self, input_filename=None, output_dir=".", theme=None):
        self.theme = theme or default_theme()
        self.blocks = []
        self.footnotes = {}
        self.current_slide_blocks = []
        self.slides = []
        self.figure_counter = 0
        self.input_filename = input_filename
        self.output_dir = output_dir
        self.pending_figures = []  # Store figure info for later generation
        self.used_structures = set()  # Structure PDFs referenced in this run
        self.pending_flowcharts = []  # Drawn once each slide's layout is known
        self.is_poster = False

    def parse(self, markdown_text: str) -> List[List[Block]]:
        """Parse markdown text and return list of slides, each containing blocks."""
        lines = markdown_text.strip().split("\n")
        # Parallel array tracking (filename, 1-indexed line number) for each entry in lines
        source_map = [(self.input_filename, j + 1) for j in range(len(lines))]
        current_block_lines = []
        current_block_start_line = None  # 1-indexed line number within source file
        current_block_source_file = None  # source file for current block

        i = 0
        while i < len(lines):
            line = lines[i].strip()

            # Skip comment lines (starting with //)
            if line.startswith("//"):
                i += 1
                continue

            # Handle include lines (starting with >#)
            if line.startswith("># "):
                include_path = line[3:].strip()
                resolved_path = self._resolve_include_path(include_path)
                try:
                    include_content = self._read_include_file(include_path)
                    # Insert the content lines at current position
                    include_lines = include_content.strip().split("\n")
                    include_source_map = [
                        (resolved_path, j + 1) for j in range(len(include_lines))
                    ]
                    lines[i : i + 1] = include_lines
                    source_map[i : i + 1] = include_source_map
                    # Don't increment i since we want to process the first included line
                    continue
                except Exception as e:
                    # If include fails, treat as comment and skip
                    print(
                        f"Warning: Could not include file '{include_path}': {e}",
                        file=sys.stderr,
                    )
                    i += 1
                    continue

            # Empty line - end current block
            if not line:
                if current_block_lines:
                    self._process_block_lines(current_block_lines, current_block_start_line, current_block_source_file)
                    current_block_lines = []
                    current_block_start_line = None
                    current_block_source_file = None
                i += 1
                continue

            # Check for section header
            if line.startswith("## "):
                if current_block_lines:
                    self._process_block_lines(current_block_lines, current_block_start_line, current_block_source_file)
                    current_block_lines = []
                    current_block_start_line = None
                    current_block_source_file = None
                self._finish_current_slide()
                section_title = line[3:].strip()
                self.current_slide_blocks.append(
                    Block(BlockType.SECTION, section_title)
                )
                i += 1
                continue

            # Check for title page (five #)
            if line.startswith("##### "):
                if current_block_lines:
                    self._process_block_lines(current_block_lines, current_block_start_line, current_block_source_file)
                    current_block_lines = []
                    current_block_start_line = None
                    current_block_source_file = None
                self._finish_current_slide()

                # Extract title from five # format
                title = line[6:].strip()  # Remove "##### "
                title = re.sub(r"#+$", "", title).strip()  # Remove trailing #

                self.current_slide_blocks.append(Block(BlockType.TITLE_PAGE, title))
                i += 1
                continue

            # Check for slide title
            if line.startswith("### "):
                if current_block_lines:
                    self._process_block_lines(current_block_lines, current_block_start_line, current_block_source_file)
                    current_block_lines = []
                    current_block_start_line = None
                    current_block_source_file = None
                self._finish_current_slide()

                # Extract title and check for special markers
                title_match = re.match(r"### (!?)(\??) (.+?) #+", line)
                if title_match:
                    hide_slide = title_match.group(1) == "!"
                    section_summary = title_match.group(2) == "?"
                    title = title_match.group(3).strip()

                    metadata = {
                        "hide_slide": hide_slide,
                        "section_summary": section_summary,
                    }
                    self.current_slide_blocks.append(
                        Block(BlockType.SLIDE_TITLE, title, metadata)
                    )
                else:
                    # Fallback for simple titles
                    title = line[4:].strip()
                    title = re.sub(r"#+$", "", title).strip()
                    metadata = {"hide_slide": False, "section_summary": False}
                    self.current_slide_blocks.append(
                        Block(BlockType.SLIDE_TITLE, title, metadata)
                    )
                i += 1
                continue

            # Check for column break
            if line == "-|-":
                if current_block_lines:
                    self._process_block_lines(current_block_lines, current_block_start_line, current_block_source_file)
                    current_block_lines = []
                    current_block_start_line = None
                    current_block_source_file = None
                self.current_slide_blocks.append(Block(BlockType.COLUMN_BREAK, ""))
                i += 1
                continue

            # Check for column section break
            if line == "---":
                if current_block_lines:
                    self._process_block_lines(current_block_lines, current_block_start_line, current_block_source_file)
                    current_block_lines = []
                    current_block_start_line = None
                    current_block_source_file = None
                self.current_slide_blocks.append(Block(BlockType.COLUMN_SECTION_BREAK, ""))
                i += 1
                continue

            # Check for poster column break (=|=): flush current slide, start sentinel slide
            if line == "=|=":
                if current_block_lines:
                    self._process_block_lines(current_block_lines, current_block_start_line, current_block_source_file)
                    current_block_lines = []
                    current_block_start_line = None
                    current_block_source_file = None
                self._finish_current_slide()
                self.is_poster = True
                self.current_slide_blocks.append(Block(BlockType.POSTER_COLUMN_BREAK, ""))
                i += 1
                continue

            # Check for poster column close (===): flush current slide, start sentinel slide
            if line == "===":
                if current_block_lines:
                    self._process_block_lines(current_block_lines, current_block_start_line, current_block_source_file)
                    current_block_lines = []
                    current_block_start_line = None
                    current_block_source_file = None
                self._finish_current_slide()
                self.is_poster = True
                self.current_slide_blocks.append(Block(BlockType.POSTER_COLUMN_CLOSE, ""))
                i += 1
                continue

            # Check for footnote definition (numbered or starred)
            if re.match(r"^\[[\d\*]+\] ", line):
                if current_block_lines:
                    self._process_block_lines(current_block_lines, current_block_start_line, current_block_source_file)
                    current_block_lines = []
                    current_block_start_line = None
                    current_block_source_file = None
                footnote_match = re.match(r"^\[([^\]]+)\] (.+)", line)
                if footnote_match:
                    footnote_num = footnote_match.group(1)
                    footnote_text = footnote_match.group(2)
                    self.footnotes[footnote_num] = footnote_text
                    self.current_slide_blocks.append(
                        Block(
                            BlockType.FOOTNOTE, footnote_text, {"number": footnote_num}
                        )
                    )
                i += 1
                continue

            # Check for image
            if line.startswith(":::") and ":" in line[3:]:
                if current_block_lines:
                    self._process_block_lines(current_block_lines, current_block_start_line, current_block_source_file)
                    current_block_lines = []
                    current_block_start_line = None
                    current_block_source_file = None
                # Parse image syntax: "::: filename.svg: Caption"
                image_match = re.match(r"^::: ([^:]+):(.*)$", line)
                if image_match:
                    image_file = image_match.group(1).strip()
                    caption = image_match.group(2).strip()
                    self.current_slide_blocks.append(
                        Block(BlockType.IMAGE, image_file, {"caption": caption})
                    )
                i += 1
                continue

            # Check for fenced code blocks (plot/schematic/code)
            if line.startswith("```"):
                if current_block_lines:
                    self._process_block_lines(current_block_lines, current_block_start_line, current_block_source_file)
                    current_block_lines = []
                    current_block_start_line = None
                    current_block_source_file = None

                # Parse fenced code block
                if line.strip().startswith("```structure"):
                    structure_block, new_i = self._parse_structure_block(
                        lines, i, source_map
                    )
                    self.current_slide_blocks.append(structure_block)
                    i = new_i
                elif line.strip().startswith("```flowchart"):
                    flowchart_block, new_i = self._parse_flowchart_block(
                        lines, i, source_map
                    )
                    self.current_slide_blocks.append(flowchart_block)
                    i = new_i
                elif "plot" in line or "schematic" in line:
                    # Handle plot/schematic blocks (generate figures)
                    plot_block, new_i = self._parse_fenced_code_block(lines, i)
                    if plot_block:
                        self.current_slide_blocks.append(plot_block)
                    i = new_i
                else:
                    # Handle generic code blocks (syntax highlighting)
                    code_block, new_i = self._parse_code_block(lines, i)
                    if code_block:
                        self.current_slide_blocks.append(code_block)
                    i = new_i
                continue

            # Collect lines for current block (preserve original spacing)
            if not current_block_lines:
                current_block_start_line = source_map[i][1]
                current_block_source_file = source_map[i][0]
            current_block_lines.append(
                lines[i]
            )  # Use original line, not stripped version
            i += 1

        # Process final block
        if current_block_lines:
            self._process_block_lines(current_block_lines, current_block_start_line, current_block_source_file)

        self._finish_current_slide()

        # Generate all pending figures now that we know each slide's layout
        self._generate_all_pending_figures()
        self._generate_pending_flowcharts()
        structures.remove_stale(self._structures_dir(), self.used_structures)

        if self.is_poster:
            self._validate_poster()

        return self.slides

    def _parse_fenced_code_block(
        self, lines: List[str], start_i: int
    ) -> Tuple[Block, int]:
        """Parse a fenced code block (plot or schematic) and generate figure."""
        start_line = lines[start_i].strip()

        # Parse the opening line: ```plot[:caption] or ```schematic[:caption]
        if start_line.startswith("```plot"):
            block_type = BlockType.PLOT
            caption_part = start_line[7:]  # Remove "```plot"
        elif start_line.startswith("```schematic"):
            block_type = BlockType.SCHEMATIC
            caption_part = start_line[12:]  # Remove "```schematic"
        else:
            return None, start_i + 1

        # Extract caption if present
        caption = ""
        if caption_part.startswith(":"):
            caption = caption_part[1:].strip()

        # Find the closing ```
        code_lines = []
        i = start_i + 1
        while i < len(lines):
            if lines[i].strip() == "```":
                break
            code_lines.append(lines[i])
            i += 1

        if i >= len(lines):
            raise ValueError(
                f"Unclosed fenced code block starting at line {start_i + 1}"
            )

        # Store figure info for later generation (after we know full slide layout)
        code = "\n".join(code_lines)
        self.figure_counter += 1

        # Create image block with placeholder filename; content updated later once
        # has_columns is known and the content hash can be computed.
        metadata = {"caption": caption, "generated": True}
        image_block = Block(BlockType.IMAGE, "", metadata)

        figure_info = {
            "code": code,
            "block_type": block_type,
            "caption": caption,
            "slide_index": len(self.slides),
            "image_block": image_block,
        }
        self.pending_figures.append(figure_info)

        return image_block, i + 1

    def _structures_dir(self) -> str:
        return os.path.normpath(
            os.path.join(self.output_dir, "..", "assets", "generated", "structures")
        )

    def _parse_structure_block(
        self, lines: List[str], start_i: int, source_map
    ) -> Tuple[Block, int]:
        """Parse a ```structure block (one SMILES per line) and draw it.

        Drawings don't depend on the slide layout, so unlike plots they are
        generated right away.
        """
        code_lines = []
        i = start_i + 1
        while i < len(lines) and lines[i].strip() != "```":
            code_lines.append(lines[i])
            i += 1
        if i >= len(lines):
            raise ValueError(
                f"Unclosed structure block starting at line {start_i + 1}"
            )

        smiles = structures.parse_smiles_lines("\n".join(code_lines))
        source_file, line_number = source_map[start_i]
        origin = f"{source_file}:{line_number}"
        if not smiles:
            raise ValueError(f"{origin}: Empty structure block")
        drawn = structures.generate_structures(
            smiles, self._structures_dir(), origin
        )
        self.used_structures.update(s.filename for s in drawn)
        block = Block(
            BlockType.STRUCTURE,
            "\n".join(smiles),
            {"files": [s.filename for s in drawn]},
        )
        return block, i + 1

    def _flowcharts_dir(self) -> str:
        return os.path.normpath(
            os.path.join(self.output_dir, "..", "assets", "generated", "flowcharts")
        )

    def _parse_flowchart_block(
        self, lines: List[str], start_i: int, source_map
    ) -> Tuple[Block, int]:
        """Parse a ```flowchart[:caption] block (DOT source).

        Like plots, the drawing depends on the slide layout (its canvas), so it
        is generated once the whole slide is known.
        """
        caption = lines[start_i].strip()[len("```flowchart"):]
        caption = caption[1:].strip() if caption.startswith(":") else ""
        code_lines = []
        i = start_i + 1
        while i < len(lines) and lines[i].strip() != "```":
            code_lines.append(lines[i])
            i += 1
        source_file, line_number = source_map[start_i]
        origin = f"{source_file}:{line_number}"
        if i >= len(lines):
            raise ValueError(f"{origin}: Unclosed flowchart block")
        source = "\n".join(code_lines).strip()
        if not source:
            raise ValueError(f"{origin}: Empty flowchart block")

        block = Block(BlockType.FLOWCHART, source, {"caption": caption})
        self.pending_flowcharts.append(
            {"block": block, "slide_index": len(self.slides), "origin": origin}
        )
        return block, i + 1

    def _slide_has_columns(self, slide_index: int) -> bool:
        blocks = (
            self.slides[slide_index]
            if slide_index < len(self.slides)
            else self.current_slide_blocks
        )
        return any(block.type == BlockType.COLUMN_BREAK for block in blocks)

    def _generate_pending_flowcharts(self):
        """Draw every flowchart for the canvas of the layout it sits in."""
        used = set()
        for pending in self.pending_flowcharts:
            block = pending["block"]
            chart = flowcharts.generate_flowchart(
                block.content,
                self._flowcharts_dir(),
                has_columns=self._slide_has_columns(pending["slide_index"]),
                is_poster=self.is_poster,
                origin=pending["origin"],
                theme=self.theme,
            )
            used.add(chart.filename)
            block.metadata.update(
                file=chart.filename, height_in=chart.height_in, shrink=chart.shrink
            )
        flowcharts.remove_stale(self._flowcharts_dir(), used)

    def _parse_code_block(
        self, lines: List[str], start_i: int
    ) -> Tuple[Block, int]:
        """Parse a generic code block for Pygments rendering."""
        start_line = lines[start_i].strip()

        # Extract language: ```lang
        match = re.match(r"^```(\w+)", start_line)
        if not match:
            return None, start_i + 1

        language = match.group(1)

        # Find the closing ```
        code_lines = []
        i = start_i + 1
        while i < len(lines):
            if lines[i].strip() == "```":
                break
            code_lines.append(lines[i])
            i += 1

        if i >= len(lines):
            raise ValueError(f"Unclosed code block starting at line {start_i + 1}")

        code = "\n".join(code_lines)
        metadata = {"language": language}
        code_block = Block(BlockType.CODE, code, metadata)

        return code_block, i + 1

    def _generate_all_pending_figures(self):
        """Generate all pending figures now that we know each slide's complete layout."""
        if not self.pending_figures:
            return

        generated_dir = os.path.normpath(
            os.path.join(self.output_dir, "..", "assets", "generated")
        )
        os.makedirs(generated_dir, exist_ok=True)

        used_hashes = set()

        print(f"Generating {len(self.pending_figures)} figures...", file=sys.stderr)

        for figure_info in tqdm(
            self.pending_figures,
            desc="Generating figures",
            unit="figure",
            file=sys.stderr,
        ):
            slide_index = figure_info["slide_index"]

            # Check if this slide has columns
            if slide_index < len(self.slides):
                slide_blocks = self.slides[slide_index]
                has_columns = any(
                    block.type == BlockType.COLUMN_BREAK for block in slide_blocks
                )
            else:
                has_columns = any(
                    block.type == BlockType.COLUMN_BREAK
                    for block in self.current_slide_blocks
                )

            code = figure_info["code"]
            block_type = figure_info["block_type"]

            hash_str = figures.compute_figure_hash(
                code, block_type, has_columns, is_poster=self.is_poster,
                axis_color=self.theme.primary_hex,
            )
            hash_filename = f"{hash_str}.pdf"
            hash_path = os.path.join(generated_dir, hash_filename)

            # Point the image block at the final content-addressed filename
            figure_info["image_block"].content = hash_filename
            used_hashes.add(hash_str)

            if not os.path.exists(hash_path):
                figures.generate_figure_file(
                    code, block_type, hash_filename, has_columns, generated_dir,
                    is_poster=self.is_poster, axis_color=self.theme.primary_hex,
                )
            figure_info["image_block"].metadata["height_fraction"] = figures.height_fraction(
                hash_path, has_columns, is_poster=self.is_poster
            )

        # Delete stale generated figures not used in this run
        for fname in os.listdir(generated_dir):
            if fname.endswith(".pdf") and fname[:-4] not in used_hashes:
                os.unlink(os.path.join(generated_dir, fname))


    def _process_block_lines(self, lines: List[str], start_line: int = None, source_file: str = None):
        """Process a block of lines to determine its type and content."""
        if not lines:
            return

        content = "\n".join(lines)

        # Highlight box: "!!! Title" followed by the statement
        first = lines[0].strip()
        if first == "!!!" or first.startswith("!!! "):
            self.current_slide_blocks.append(
                self._highlight_block(lines, start_line, source_file)
            )
            return

        # Check for equation ($$ may be preceded by a heading line in the same block)
        equation_start = next(
            (i for i, l in enumerate(lines) if l.startswith("$$")), -1
        )
        if equation_start >= 0:
            remaining = lines[equation_start:]
            # Find where the equation ends within the remaining lines
            equation_end = -1
            for i, line in enumerate(remaining):
                if line.endswith("$$") and (i > 0 or remaining[0].strip() != "$$"):
                    equation_end = i
                    break

            if equation_end >= 0:
                heading_lines = lines[:equation_start]
                equation_lines = remaining[: equation_end + 1]
                annotation_lines = remaining[equation_end + 1 :]

                annotation_start_line = None
                if start_line is not None:
                    annotation_start_line = (
                        start_line + equation_start + equation_end + 1
                    )

                self.current_slide_blocks.append(
                    Block(
                        BlockType.ANNOTATED_EQUATION,
                        content,
                        {
                            "equation": "\n".join(equation_lines),
                            "annotations": (
                                "\n".join(annotation_lines) if annotation_lines else ""
                            ),
                            "heading": "\n".join(heading_lines),
                            "start_line": start_line,
                            "annotation_start_line": annotation_start_line,
                            "source_filename": source_file if source_file is not None else self.input_filename,
                        },
                    )
                )
                return

        # Check for table (markdown table syntax)
        if self._is_markdown_table(lines):
            self.current_slide_blocks.append(Block(BlockType.TABLE, content))
            return

        # Check for list (lines starting with - or numbered, or heading followed by dashes)
        has_dashes = any(line.strip().startswith("-") for line in lines)

        # Check for proper heading followed by list items
        # All lines after the first must be either empty or start with optional whitespace + dash + whitespace
        has_proper_heading = False
        if len(lines) > 1 and not lines[0].strip().startswith("-") and has_dashes:
            # Check that all lines after the first are either empty or proper list items
            lines_after_heading = lines[1:]
            has_proper_heading = all(
                not line.strip() or re.match(r"^\s*-(\s|$)", line)
                for line in lines_after_heading
            )

        is_all_dashes = all(
            line.strip().startswith("-") or not line.strip()
            for line in lines
            if line.strip()
        )

        if has_dashes and (is_all_dashes or has_proper_heading):
            self.current_slide_blocks.append(Block(BlockType.LIST, content))
            return

        # Default to text block
        self.current_slide_blocks.append(Block(BlockType.TEXT, content))

    def _highlight_block(
        self, lines: List[str], start_line: int = None, source_file: str = None
    ) -> Block:
        """Build a ``!!! Title`` highlight block.

        The statement is a single paragraph of plain text and inline math: it is
        pushed straight into LaTeX, so other blocks cannot nest inside it.
        """
        source_file = source_file if source_file is not None else self.input_filename
        start_line = start_line or 1

        def fail(offset: int, message: str):
            raise ValueError(f"{source_file}:{start_line + offset}: {message}")

        title = lines[0].strip()[3:].strip()
        if not title:
            fail(0, "Highlight block needs a title: '!!! Title'")
        body = [line.strip() for line in lines[1:]]
        if not any(body):
            fail(0, "Highlight block needs a statement below its title")
        for offset, line in enumerate(body, start=1):
            if line.startswith("$$"):
                fail(offset, "Highlight blocks take inline math only, not $$ equations")
            if re.match(r"^-(\s|$)", line) or re.match(r"^\d+\.\s", line):
                fail(offset, "Highlight blocks cannot contain lists")
            if line.startswith("|"):
                fail(offset, "Highlight blocks cannot contain tables")
            if line.startswith("!!!"):
                fail(offset, "Highlight blocks cannot be nested; separate them by a blank line")
        return Block(BlockType.HIGHLIGHT, "\n".join(body), {"title": title})

    def _is_markdown_table(self, lines: List[str]) -> bool:
        """Check if lines represent a markdown table."""
        if len(lines) < 2:
            return False

        # Look for separator line (second line should contain |---|---|)
        for i, line in enumerate(lines):
            line = line.strip()
            if i == 0:
                # First line should have pipes
                if not ("|" in line):
                    continue
            elif re.match(r"^\s*\|?[\s\-\|:]+\|?\s*$", line):
                # This is a separator line, check if previous line had pipes
                if i > 0 and "|" in lines[i - 1]:
                    return True
        return False

    def _validate_poster(self):
        """Raise ValueError if any slide mixes a poster separator with other content."""
        poster_sep_types = {BlockType.POSTER_COLUMN_BREAK, BlockType.POSTER_COLUMN_CLOSE}
        for slide in self.slides:
            has_sep = any(b.type in poster_sep_types for b in slide)
            has_other = any(b.type not in poster_sep_types for b in slide)
            if has_sep and has_other:
                raise ValueError(
                    "A poster separator (=|= or ===) must stand alone between box titles, "
                    "with no other content on the same slide."
                )

    def _finish_current_slide(self):
        """Finish current slide and add to slides list."""
        if self.current_slide_blocks:
            self.slides.append(self.current_slide_blocks.copy())
            self.current_slide_blocks = []

    def _resolve_include_path(self, include_path: str) -> str:
        """Resolve an include path relative to the input file's directory."""
        if self.input_filename and not os.path.isabs(include_path):
            return os.path.join(os.path.dirname(self.input_filename), include_path)
        return include_path

    def _read_include_file(self, include_path: str) -> str:
        """Read and return the content of an include file."""
        include_path = self._resolve_include_path(include_path)
        with open(include_path, "r", encoding="utf-8") as f:
            return f.read()