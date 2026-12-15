import { LitElement, html, nothing } from 'lit'
import type { TemplateResult } from 'lit'
import { customElement, property, state } from 'lit/decorators.js'
import { HttpError, addProjectFile, deleteProjectFile, getFiles, uploadProjectStl } from '../api'
import { renderIcon } from '../icons'
import type { ProjectFile } from '../types'

const MODEL_FILE_TYPES = '.stl,.3mf,.scad,.step,.stp,.obj,.f3d,.FCStd'

function findBaseName(path: string): string {
  return path.split('/').pop() ?? path
}

function describeFileKind(file: ProjectFile): string {
  if (file.type === 'gcode') return 'G-code · linked'
  return file.type.toUpperCase()
}

/** The files panel of a project: the G-code linked to it and the model files uploaded to it. */
@customElement('project-files-section')
export class ProjectFilesSection extends LitElement {
  @property({ attribute: false }) files: ProjectFile[] = []
  @property({ type: Number }) projectId = 0
  @property({ attribute: false }) listGcodeFiles: () => Promise<string[]> = async () =>
    (await getFiles()).map((file) => file.filename)
  @property({ attribute: false }) linkGcodeFile: (filename: string) => Promise<ProjectFile> = (filename) =>
    addProjectFile(this.projectId, { type: 'gcode', filename })
  @property({ attribute: false }) uploadStl: (file: File) => Promise<ProjectFile> = (file) =>
    uploadProjectStl(this.projectId, file, file.name)
  @property({ attribute: false }) removeFile: (fileIdentifier: number) => Promise<unknown> = (fileIdentifier) =>
    deleteProjectFile(this.projectId, fileIdentifier)

  @property({ attribute: false }) printFile: (filename: string) => void = (filename) =>
    document.querySelector<HTMLElement & { tryPrint(name: string): void }>('print-ready-modal')?.tryPrint(filename)

  @state() private isPickerOpen = false
  @state() private failure = ''
  @state() private gcodeFilenames: string[] = []
  @state() private failedThumbnails = new Set<number>()

  createRenderRoot() {
    return this
  }

  private async attempt(action: () => Promise<void>): Promise<void> {
    try {
      await action()
      this.failure = ''
    } catch (error) {
      this.failure = (error instanceof HttpError && error.detail) || 'That did not work. Try again.'
    }
  }

  private reportFiles(files: ProjectFile[]): void {
    this.files = files
    this.dispatchEvent(new CustomEvent('files-changed', { detail: files, bubbles: true }))
  }

  private openPicker(): Promise<void> {
    return this.attempt(() => this.showPicker())
  }

  private async showPicker(): Promise<void> {
    this.gcodeFilenames = await this.listGcodeFiles()
    this.isPickerOpen = true
  }

  private closePicker(): void {
    this.isPickerOpen = false
  }

  private closePickerOnBackdrop(click: Event): void {
    if (click.target === click.currentTarget) this.closePicker()
  }

  private linkFile(filename: string): Promise<void> {
    return this.attempt(() => this.addLinkedFile(filename))
  }

  private async addLinkedFile(filename: string): Promise<void> {
    const file = await this.linkGcodeFile(filename)
    this.closePicker()
    this.reportFiles([...this.files, file])
  }

  private handleUpload(event: Event): Promise<void> {
    const input = event.target as HTMLInputElement
    const chosenFile = input.files?.[0]
    if (!chosenFile) return Promise.resolve()
    return this.attempt(() => this.addUploadedFile(input, chosenFile))
  }

  private async addUploadedFile(input: HTMLInputElement, chosenFile: File): Promise<void> {
    const file = await this.uploadStl(chosenFile)
    input.value = ''
    this.reportFiles([...this.files, file])
  }

  private removeProjectFile(fileIdentifier: number): Promise<void> {
    return this.attempt(() => this.dropFile(fileIdentifier))
  }

  private async dropFile(fileIdentifier: number): Promise<void> {
    await this.removeFile(fileIdentifier)
    this.reportFiles(this.files.filter((file) => file.id !== fileIdentifier))
  }

  private renderPrintButton(file: ProjectFile): TemplateResult | typeof nothing {
    if (file.type !== 'gcode') return nothing
    return html`<button
      class="button flat small file-print"
      aria-label="Print ${findBaseName(file.filename)}"
      @click=${() => this.printFile(file.filename)}
    >
      ${renderIcon('play', 12)}Print
    </button>`
  }

  private renderThumbnail(file: ProjectFile): TemplateResult {
    const source = `/api/files/thumbnail/from-gcode?filename=${encodeURIComponent(file.filename)}`
    return html`<img
      src=${source}
      alt=""
      loading="lazy"
      @error=${() => (this.failedThumbnails = new Set([...this.failedThumbnails, file.id]))}
    />`
  }

  private renderFileIcon(file: ProjectFile): TemplateResult {
    const hasThumbnail = file.type === 'gcode' && !this.failedThumbnails.has(file.id)
    return html`<span class="muted file-icon ${hasThumbnail ? 'thumbnail' : ''}"
      >${hasThumbnail ? this.renderThumbnail(file) : renderIcon('file', 16)}</span
    >`
  }

  private renderFile(file: ProjectFile): TemplateResult {
    return html`<div class="file-row">
      ${this.renderFileIcon(file)}
      <span class="monospace file-name">${file.label ?? findBaseName(file.filename)}</span>
      <span class="muted file-kind">${describeFileKind(file)}</span>
      ${this.renderPrintButton(file)}
      <button
        class="button flat icon-only small file-remove"
        aria-label="Remove file"
        @click=${() => this.removeProjectFile(file.id)}
      >
        ${renderIcon('trash', 14)}
      </button>
    </div>`
  }

  private renderFailure(): TemplateResult | typeof nothing {
    return this.failure ? html`<div class="files-failure" role="alert">${this.failure}</div>` : nothing
  }

  private renderFiles(): TemplateResult {
    if (this.files.length === 0) return html`<div class="muted">No files yet</div>`
    return html`${this.files.map((file) => this.renderFile(file))}`
  }

  private renderGcodeChoice(filename: string): TemplateResult {
    return html`<button class="gcode-choice monospace" @click=${() => this.linkFile(filename)}>${filename}</button>`
  }

  private renderPickerChoices(): TemplateResult {
    if (this.gcodeFilenames.length === 0) return html`<div class="muted">No G-code files on the printer</div>`
    return html`${this.gcodeFilenames.map((filename) => this.renderGcodeChoice(filename))}`
  }

  private renderPicker(): TemplateResult | typeof nothing {
    if (!this.isPickerOpen) return nothing
    return html`<div class="modal-backdrop" @click=${this.closePickerOnBackdrop}>
      <div class="panel gcode-picker" role="dialog" aria-label="Select a G-code file">
        <div class="section-header">
          Select a G-code file
          <button class="button flat icon-only small" aria-label="Close" @click=${this.closePicker}>
            ${renderIcon('close', 14)}
          </button>
        </div>
        <div class="gcode-choices">${this.renderPickerChoices()}</div>
      </div>
    </div>`
  }

  render(): TemplateResult {
    return html`<section class="panel files-panel" aria-label="Files">
      <div class="section-header panel-header">
        Files
        <span class="panel-actions">
          <label class="button panel-action">
            ${renderIcon('upload', 14)}<span class="long-label">Upload STL</span><span class="short-label">STL</span>
            <input type="file" accept=${MODEL_FILE_TYPES} hidden @change=${this.handleUpload} />
          </label>
          <button class="button panel-action primary" @click=${this.openPicker}>
            ${renderIcon('plus', 14)}<span class="long-label">Link G-code</span><span class="short-label">G-code</span>
          </button>
        </span>
      </div>
      <div class="panel-body">${this.renderFiles()}${this.renderFailure()}</div>
      ${this.renderPicker()}
    </section>`
  }
}

declare global {
  interface HTMLElementTagNameMap {
    'project-files-section': ProjectFilesSection
  }
}
