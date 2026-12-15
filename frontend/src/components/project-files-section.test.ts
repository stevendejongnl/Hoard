import { afterEach, describe, expect, it, vi } from 'vitest'
import './project-files-section'
import type { ProjectFilesSection } from './project-files-section'
import type { ProjectFile } from '../types'

function createFile(overrides: Partial<ProjectFile>): ProjectFile {
  return { id: 1, project_id: 7, type: 'gcode', filename: 'plate.gcode', label: null, ...overrides }
}

class FakeProjectFiles {
  gcodeFilenames = ['plate.gcode', 'folder/lid.gcode']
  linkedFilenames: string[] = []
  uploadedNames: string[] = []
  removedIdentifiers: number[] = []
  printedFilenames: string[] = []

  listGcodeFiles = async () => this.gcodeFilenames

  linkGcodeFile = async (filename: string) => {
    this.linkedFilenames.push(filename)
    return createFile({ id: 10, filename })
  }

  uploadStl = async (file: File) => {
    this.uploadedNames.push(file.name)
    return createFile({ id: 11, type: 'stl', filename: file.name, label: file.name })
  }

  removeFile = async (fileIdentifier: number) => {
    this.removedIdentifiers.push(fileIdentifier)
  }

  printFile = (filename: string) => {
    this.printedFilenames.push(filename)
  }
}

const mountedSections: ProjectFilesSection[] = []

async function mountSection(project: FakeProjectFiles, files: ProjectFile[]): Promise<ProjectFilesSection> {
  const section = document.createElement('project-files-section') as ProjectFilesSection
  section.files = files
  section.listGcodeFiles = project.listGcodeFiles
  section.linkGcodeFile = project.linkGcodeFile
  section.uploadStl = project.uploadStl
  section.removeFile = project.removeFile
  section.printFile = project.printFile
  document.body.appendChild(section)
  mountedSections.push(section)
  await section.updateComplete
  return section
}

function listenForChanges(section: ProjectFilesSection): ProjectFile[][] {
  const changes: ProjectFile[][] = []
  section.addEventListener('files-changed', (event) => changes.push((event as CustomEvent).detail))
  return changes
}

function findButton(section: ProjectFilesSection, label: string): HTMLButtonElement {
  const buttons = [...section.querySelectorAll('button')]
  return buttons.find((button) => button.textContent?.includes(label)) as HTMLButtonElement
}

afterEach(() => {
  mountedSections.splice(0).forEach((section) => section.remove())
})

describe('project-files-section', () => {
  it('lists the files by name without their folder', async () => {
    const files = [createFile({ id: 1, filename: 'folder/plate.gcode' }), createFile({ id: 2, label: 'Gear' })]
    const section = await mountSection(new FakeProjectFiles(), files)
    const names = [...section.querySelectorAll('.file-name')].map((name) => name.textContent?.trim())
    expect(names).toEqual(['plate.gcode', 'Gear'])
  })

  it('says what kind of file each one is', async () => {
    const files = [createFile({ id: 1 }), createFile({ id: 2, type: 'stl', filename: 'gear.stl' })]
    const section = await mountSection(new FakeProjectFiles(), files)
    const kinds = [...section.querySelectorAll('.file-kind')].map((kind) => kind.textContent?.trim())
    expect(kinds).toEqual(['G-code · linked', 'STL'])
  })

  it('shows the thumbnail of a gcode file', async () => {
    const files = [createFile({ id: 1, filename: 'folder/plate one.gcode' })]
    const section = await mountSection(new FakeProjectFiles(), files)
    const image = section.querySelector('.file-row img') as HTMLImageElement
    expect(image.getAttribute('src')).toBe('/api/files/thumbnail/from-gcode?filename=folder%2Fplate%20one.gcode')
  })

  it('shows the file icon when the thumbnail cannot be loaded', async () => {
    const section = await mountSection(new FakeProjectFiles(), [createFile({ id: 1 })])
    section.querySelector('.file-row img')?.dispatchEvent(new Event('error'))
    await section.updateComplete
    expect(section.querySelector('.file-row img')).toBeNull()
    expect(section.querySelector('.file-row .file-icon svg')).not.toBeNull()
  })

  it('shows the file icon and no thumbnail for a model file', async () => {
    const files = [createFile({ id: 2, type: 'stl', filename: 'gear.stl' })]
    const section = await mountSection(new FakeProjectFiles(), files)
    expect(section.querySelector('.file-row img')).toBeNull()
    expect(section.querySelector('.file-row .file-icon svg')).not.toBeNull()
  })

  it('names a 3MF file as a 3MF and not as an STL', async () => {
    const section = await mountSection(new FakeProjectFiles(), [createFile({ id: 3, type: '3mf', filename: 'a.3mf' })])
    expect(section.querySelector('.file-kind')?.textContent?.trim()).toBe('3MF')
  })

  it('says there are no files yet when the project has none', async () => {
    const section = await mountSection(new FakeProjectFiles(), [])
    expect(section.querySelector('.panel-body')?.textContent).toContain('No files yet')
  })

  it('offers the gcode files of the printer to link', async () => {
    const section = await mountSection(new FakeProjectFiles(), [])
    findButton(section, 'Link G-code').click()
    await vi.waitFor(() => expect(section.querySelectorAll('.gcode-choice')).toHaveLength(2))
  })

  it('says so when the printer has no gcode files', async () => {
    const project = new FakeProjectFiles()
    project.gcodeFilenames = []
    const section = await mountSection(project, [])
    findButton(section, 'Link G-code').click()
    await vi.waitFor(() => expect(section.querySelector('.gcode-picker')?.textContent).toContain('No G-code files'))
  })

  it('links the chosen gcode file, reports the new list and closes the picker', async () => {
    const project = new FakeProjectFiles()
    const section = await mountSection(project, [createFile({ id: 1 })])
    const changes = listenForChanges(section)
    findButton(section, 'Link G-code').click()
    await vi.waitFor(() => expect(section.querySelectorAll('.gcode-choice')).toHaveLength(2))
    ;(section.querySelectorAll('.gcode-choice')[1] as HTMLElement).click()
    await vi.waitFor(() => expect(changes).toHaveLength(1))
    expect(project.linkedFilenames).toEqual(['folder/lid.gcode'])
    expect(changes[0].map((file) => file.id)).toEqual([1, 10])
    await section.updateComplete
    expect(section.querySelector('.gcode-picker')).toBeNull()
  })

  it('uploads a chosen model file and reports the new list', async () => {
    const project = new FakeProjectFiles()
    const section = await mountSection(project, [])
    const changes = listenForChanges(section)
    const input = section.querySelector('input[type="file"]') as HTMLInputElement
    const file = new File(['solid'], 'gear.stl')
    Object.defineProperty(input, 'files', { value: [file] })
    input.dispatchEvent(new Event('change', { bubbles: true }))
    await vi.waitFor(() => expect(changes).toHaveLength(1))
    expect(project.uploadedNames).toEqual(['gear.stl'])
    expect(changes[0][0].filename).toBe('gear.stl')
  })

  it('removes a file and reports the remaining list', async () => {
    const project = new FakeProjectFiles()
    const section = await mountSection(project, [createFile({ id: 1 }), createFile({ id: 2, filename: 'b.gcode' })])
    const changes = listenForChanges(section)
    ;(section.querySelectorAll('.file-remove')[0] as HTMLElement).click()
    await vi.waitFor(() => expect(changes).toHaveLength(1))
    expect(project.removedIdentifiers).toEqual([1])
    expect(changes[0].map((file) => file.id)).toEqual([2])
  })

  it('reports both files when two uploads finish one after the other', async () => {
    const project = new FakeProjectFiles()
    const section = await mountSection(project, [])
    let next = 20
    section.uploadStl = async (file) => createFile({ id: next++, type: 'stl', filename: file.name })
    const changes = listenForChanges(section)
    const input = section.querySelector('input[type="file"]') as HTMLInputElement
    for (const name of ['a.stl', 'b.stl']) {
      Object.defineProperty(input, 'files', { value: [new File(['solid'], name)], configurable: true })
      input.dispatchEvent(new Event('change', { bubbles: true }))
      await vi.waitFor(() => expect(changes.length).toBeGreaterThan(0))
    }
    await vi.waitFor(() => expect(changes).toHaveLength(2))
    expect(changes[1].map((file) => file.id)).toEqual([20, 21])
  })

  it('says so when an upload fails, and reports nothing', async () => {
    const section = await mountSection(new FakeProjectFiles(), [])
    section.uploadStl = async () => {
      throw new Error('offline')
    }
    const changes = listenForChanges(section)
    const input = section.querySelector('input[type="file"]') as HTMLInputElement
    Object.defineProperty(input, 'files', { value: [new File(['solid'], 'gear.stl')] })
    input.dispatchEvent(new Event('change', { bubbles: true }))
    await vi.waitFor(() => expect(section.querySelector('.files-failure')).not.toBeNull())
    expect(changes).toEqual([])
  })

  it('says so when linking a gcode file fails', async () => {
    const section = await mountSection(new FakeProjectFiles(), [])
    section.linkGcodeFile = async () => {
      throw new Error('offline')
    }
    findButton(section, 'Link G-code').click()
    await vi.waitFor(() => expect(section.querySelectorAll('.gcode-choice')).toHaveLength(2))
    ;(section.querySelectorAll('.gcode-choice')[0] as HTMLElement).click()
    await vi.waitFor(() => expect(section.querySelector('.files-failure')).not.toBeNull())
  })

  it('says so when the gcode files of the printer cannot be listed', async () => {
    const section = await mountSection(new FakeProjectFiles(), [])
    section.listGcodeFiles = async () => {
      throw new Error('offline')
    }
    findButton(section, 'Link G-code').click()
    await vi.waitFor(() => expect(section.querySelector('.files-failure')).not.toBeNull())
    expect(section.querySelector('.gcode-picker')).toBeNull()
  })

  it('says so when removing a file fails, and reports nothing', async () => {
    const section = await mountSection(new FakeProjectFiles(), [createFile({ id: 1 })])
    section.removeFile = async () => {
      throw new Error('offline')
    }
    const changes = listenForChanges(section)
    ;(section.querySelectorAll('.file-remove')[0] as HTMLElement).click()
    await vi.waitFor(() => expect(section.querySelector('.files-failure')).not.toBeNull())
    expect(changes).toEqual([])
  })

  it('offers a Print button on the gcode files only', async () => {
    const files = [createFile({ id: 1 }), createFile({ id: 2, type: 'stl', filename: 'gear.stl' })]
    const section = await mountSection(new FakeProjectFiles(), files)
    const rows = [...section.querySelectorAll('.file-row')]
    expect(rows.map((row) => row.querySelector('.file-print') !== null)).toEqual([true, false])
  })

  it('names the file in the Print button for screen readers', async () => {
    const section = await mountSection(new FakeProjectFiles(), [createFile({ filename: 'folder/plate.gcode' })])
    expect(section.querySelector('.file-print')?.getAttribute('aria-label')).toBe('Print plate.gcode')
  })

  it('opens the print popup for the file', async () => {
    const project = new FakeProjectFiles()
    const section = await mountSection(project, [createFile({ filename: 'folder/plate.gcode' })])
    ;(section.querySelector('.file-print') as HTMLElement).click()
    expect(project.printedFilenames).toEqual(['folder/plate.gcode'])
  })
})
